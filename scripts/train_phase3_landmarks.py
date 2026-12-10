"""Development pilots for FL and outer-to-outer BPD landmarks."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
import tensorflow as tf

ROOT=Path("data/phase2")
OUT=Path("data/phase3")
SIZE=96


def development(anatomy, landmark):
    candidates={}
    duplicates=set()
    with (ROOT/"biometry_landmark_annotations"/f"{anatomy}_Train.csv").open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            patient=row.get("SubjectID") or row.get("Patient")
            if not patient:
                continue
            fold=hashlib.sha256(patient.encode()).digest()[0]<50
            try:
                spacing=float(row["px_to_mm_rate"])
                points=np.array(sorted((float(row[f"{landmark}_{index}_x"]),
                                        float(row[f"{landmark}_{index}_y"])) for index in (1,2)))
                dims=(int(2*float(row["center_w"])),int(2*float(row["center_h"])))
                path=ROOT/"fetal_original"/row["image_name"]
                with Image.open(path) as source:
                    gray=source.convert("L")
                    if gray.size!=dims:
                        continue
                    digest=hashlib.sha256(str(dims).encode()+gray.tobytes()).digest()
                    image=np.asarray(gray.resize((SIZE,SIZE),Image.Resampling.BILINEAR))
            except (ValueError,OSError):
                continue
            if not np.isfinite([spacing,*points.ravel()]).all() or spacing<=0 or np.any(points<0) or np.any(points>=dims):
                continue
            if digest in candidates:
                if candidates[digest][0]!=fold:
                    duplicates.add(digest)
                continue
            candidates[digest]=(fold,image,points/np.array(dims),np.array(dims)*spacing)
    rows=[row for digest,row in candidates.items() if digest not in duplicates]
    sets=[]
    for split in (False,True):
        matching=[row for row in rows if row[0]==split]
        _,images,coordinates,scaling=zip(*matching)
        sets.append((np.stack(images)[...,None].astype(np.float32)/255,np.stack(coordinates).astype(np.float32),np.stack(scaling)))
    return sets


def build(heatmap):
    layer=tf.keras.layers
    inputs=layer.Input((SIZE,SIZE,1))
    x=inputs
    skips=[]
    for filters in (16,24,48):
        for _ in range(2):
            x=layer.Conv2D(filters,3,padding="same",activation="relu")(x)
        skips.append(x)
        x=layer.MaxPool2D()(x)
    if heatmap:
        for filters,skip in zip((48,24,16),reversed(skips)):
            x=layer.Conv2DTranspose(filters,2,strides=2)(x)
            x=layer.Concatenate()([x,skip])
            x=layer.Conv2D(filters,3,padding="same",activation="relu")(x)
        x=layer.Conv2D(2,1)(x)
        output=layer.Permute((2,1))(layer.Reshape((SIZE*SIZE,2))(x))
    else:
        x=layer.Flatten()(x)
        x=layer.Dense(128,activation="relu")(x)
        output=layer.Reshape((2,2))(layer.Dense(4,activation="sigmoid")(x))
    return tf.keras.Model(inputs,output)


def heatmaps(points):
    yy,xx=np.mgrid[:SIZE,:SIZE]
    grid=np.stack([xx,yy],axis=-1).reshape(1,1,-1,2)
    distance=np.sum((grid-(points[:,:,None,:]*SIZE-.5))**2,axis=-1)
    p=np.exp(-distance/8).astype(np.float32)
    return p/p.sum(axis=-1,keepdims=True)


def errors(coords,true,scale):
    physical=(coords-true)*scale[:,None,:]
    reversed_physical=(coords[:,::-1,:]-true)*scale[:,None,:]
    endpoints=np.minimum(np.linalg.norm(physical,axis=2).mean(1),np.linalg.norm(reversed_physical,axis=2).mean(1))
    lengths=lambda points: np.linalg.norm((points[:,1,:]-points[:,0,:])*scale,axis=1)
    delta=lengths(coords)-lengths(true)
    return {"cases":len(delta),"endpoint_mae_mm":float(endpoints.mean()),
            "mae_mm":float(np.abs(delta).mean()),"rmse_mm":float(np.sqrt((delta**2).mean())),
            "absolute_p95_mm":float(np.quantile(np.abs(delta),.95))}


def run(anatomy, landmark):
    train,val=development(anatomy,landmark)
    outcome={}
    for variant in ("coordinate","spatial_heatmap"):
        tf.keras.utils.set_random_seed(42)
        is_heat=variant=="spatial_heatmap"
        model=build(is_heat)
        target,validation_target=(heatmaps(train[1]),heatmaps(val[1])) if is_heat else (train[1],val[1])
        loss=tf.keras.losses.CategoricalCrossentropy(from_logits=True) if is_heat else tf.keras.losses.Huber(.08)
        model.compile(optimizer=tf.keras.optimizers.AdamW(learning_rate=.0008),loss=loss,jit_compile=False)
        path=OUT/f"{landmark}_{variant}.keras"
        model.fit(train[0],target,validation_data=(val[0],validation_target),batch_size=8,epochs=8,verbose=2,
                  callbacks=[tf.keras.callbacks.ModelCheckpoint(path,save_best_only=True),
                             tf.keras.callbacks.EarlyStopping(patience=3)])
        model=tf.keras.models.load_model(path,compile=False)
        pred=model.predict(val[0],batch_size=8,verbose=0)
        if is_heat:
            idx=pred.argmax(-1)
            pred=(np.stack((idx%SIZE,idx//SIZE),axis=-1)+.5)/SIZE
        outcome[variant]=errors(pred,val[1],val[2])
        (OUT/f"{landmark}_development.json").write_text(json.dumps(outcome,indent=2))
        print(landmark,variant,outcome[variant],flush=True)
    return outcome


if __name__=="__main__":
    run("Femur","fl")
    run("Head","bpd")
