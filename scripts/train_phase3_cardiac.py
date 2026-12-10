"""Train and evaluate a multi-structure nested U-Net on the audited FOCUS fold."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image
import tensorflow as tf

SOURCE=Path("data/phase2")
TARGET=Path("data/phase3")
SIZE=128


def batches():
    result={}
    for row in csv.DictReader((SOURCE/"focus_cardiac_audited.csv").open()):
        with Image.open(SOURCE/row["image"]) as image:
            gray=np.asarray(image.convert("L").resize((SIZE,SIZE),Image.Resampling.BILINEAR))
        masks=[]
        for label in ("cardiac","thorax"):
            with Image.open(SOURCE/row["mask"].replace("-cardiac.png",f"-{label}.png")) as mask:
                masks.append(np.asarray(mask.convert("L").resize((SIZE,SIZE),Image.Resampling.NEAREST))>0)
        result.setdefault(row["split"],[]).append((gray[...,None],np.stack(masks,axis=-1)))
    for key,rows in result.items():
        images,masks=zip(*rows)
        result[key]=(np.asarray(images,dtype=np.float32)/255,np.asarray(masks,dtype=np.float32))
    return result


def build():
    layers=tf.keras.layers
    inputs=layers.Input((SIZE,SIZE,1))
    grid={}
    filters=(16,32,64,96)
    def conv(x,level):
        for _ in range(2):
            x=layers.Conv2D(filters[level],3,padding="same",activation="relu")(x)
        return x
    for depth in range(4):
        x=inputs if depth==0 else layers.MaxPool2D()(grid[depth-1,0])
        grid[depth,0]=conv(x,depth)
    for stage in range(1,4):
        for depth in range(4-stage):
            upward=layers.UpSampling2D(interpolation="bilinear")(grid[depth+1,stage-1])
            grid[depth,stage]=conv(layers.Concatenate()([*[grid[depth,i] for i in range(stage)],upward]),depth)
    output=layers.Conv2D(2,1,activation="sigmoid",dtype="float32")(grid[0,3])
    return tf.keras.Model(inputs,output)


def objective(name):
    def loss(y,p):
        tp=tf.reduce_sum(y*p,axis=(1,2))
        fp=tf.reduce_sum((1-y)*p,axis=(1,2))
        fn=tf.reduce_sum(y*(1-p),axis=(1,2))
        if name=="tversky":
            return tf.reduce_mean(1-(tp+1)/(tp+.35*fp+.65*fn+1))
        point=tf.where(y>0.5,p,1-p)
        focal=-tf.reduce_mean((1-point)**2*tf.math.log(tf.clip_by_value(point,1e-7,1)))
        return tf.reduce_mean(1-(2*tp+1)/(2*tp+fp+fn+1))+focal
    return loss


def score(model,data):
    images,truth=data
    reference=truth>0.5
    predicted=model.predict(images,batch_size=8,verbose=0)>=0.5
    overlap=(predicted&reference).sum((1,2))
    union=(predicted|reference).sum((1,2))
    dice=2*overlap/np.maximum(1,predicted.sum((1,2))+reference.sum((1,2)))
    iou=overlap/np.maximum(1,union)
    return {key:{"dice":float(dice[:,i].mean()),"iou":float(iou[:,i].mean()),"n":len(images)}
            for i,key in enumerate(("cardiac","thorax"))}


def main(epochs):
    data=batches()
    validation={}
    for name in ("dice_focal","tversky"):
        tf.keras.utils.set_random_seed(42)
        model=build()
        model.compile(optimizer=tf.keras.optimizers.AdamW(learning_rate=.0008),
                      loss=objective(name),jit_compile=False)
        checkpoint=TARGET/f"focus_nested_{name}.keras"
        model.fit(*data["train"],validation_data=data["validation"],batch_size=8,epochs=epochs,verbose=2,
                  callbacks=[tf.keras.callbacks.ModelCheckpoint(checkpoint,save_best_only=True)])
        validation[name]=score(tf.keras.models.load_model(checkpoint,compile=False),data["validation"])
    winner=max(validation,key=lambda key:validation[key]["cardiac"]["dice"])
    selected=tf.keras.models.load_model(TARGET/f"focus_nested_{winner}.keras",compile=False)
    report={"validation":validation,"selected_on_cardiac_dice":winner,
            "historical_test_resized_128":score(selected,data["test"]),
            "unit":"pixel masks on resized grid; supplied case split, no verified patient identifiers"}
    (TARGET/"cardiac_experiment.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs",type=int,default=8)
    main(parser.parse_args().epochs)
