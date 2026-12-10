"""Train and freeze a research hierarchy on saved ultrasound encoder embeddings."""
import csv
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from train_phase2 import save

ROOT=Path("data/phase4")
SOURCE=Path("data/phase3/features/v2s")
REGIONS=[0,1,2,2,2,3]
BRAIN=(2,3,4)


def read(fold):
    with np.load(SOURCE/f"{fold}.npz") as archive:
        return {key:archive[key] for key in ("features","labels","paths","classes","logits")}


class Hierarchy(nn.Module):
    def __init__(self, features):
        super().__init__()
        self.embedding=nn.Sequential(nn.LayerNorm(features),nn.Linear(features,128),nn.GELU(),nn.Dropout(.12))
        self.validity=nn.Linear(128,1)
        self.fetal=nn.Linear(128,1)
        self.region=nn.Linear(128,4)
        self.brain=nn.Linear(128,3)
        self.suitable=nn.Linear(128,1)

    def forward(self, features):
        z=self.embedding(features)
        return z,self.validity(z).flatten(),self.fetal(z).flatten(),self.region(z),self.brain(z),self.suitable(z).flatten()


def contrastive(z, classes):
    similarities=F.normalize(z.float(),dim=1)@F.normalize(z.float(),dim=1).T/.12
    self_mask=torch.eye(len(z),device=z.device,dtype=torch.bool)
    positive=(classes[:,None]==classes[None,:])&~self_mask
    normalizer=torch.logsumexp(similarities.masked_fill(self_mask,-torch.inf),dim=1)
    return ((normalizer[:,None]-similarities).masked_fill(~positive,0).sum(1)/positive.sum(1).clamp_min(1)).mean()


def composite(raw,region,brain):
    p=region.float().softmax(1)
    b=brain.float().softmax(1)*p[:,2:3]
    hierarchical=torch.cat([p[:,:2],b,p[:,3:4]],1)
    return .5*raw.float().softmax(1)+.5*hierarchical


@torch.inference_mode()
def predict(model,data):
    model.eval()
    x=torch.as_tensor(data["features"],device="cuda")
    raw=torch.as_tensor(data["logits"],device="cuda")
    z,valid,fetal,region,brain,suitable=model(x)
    return composite(raw,region,brain).cpu().numpy(),torch.stack([valid.sigmoid(),fetal.sigmoid(),suitable.sigmoid()],1).cpu().numpy()


def prepare():
    valid,validation,cal,unknown=[read(fold) for fold in ("train","validation","calibration","ood_dev")]
    blocked=set()
    with Path("data/phase2/core.csv").open() as handle:
        for row in csv.DictReader(handle):
            if row["split"]!="train":
                blocked.add(row["patient"].rsplit("/",1)[-1])
    groups=unknown["classes"][unknown["labels"]]
    keep=np.ones(len(groups),bool)
    for i,(path,group) in enumerate(zip(unknown["paths"],groups)):
        if group in {"other_brain_plane","maternal_cervix"}:
            stem=Path(path).stem
            keep[i]=stem.startswith("Patient") and str(int(stem[7:].split("_")[0])) not in blocked
    x=np.concatenate((valid["features"],unknown["features"][keep]))
    group=np.concatenate((np.full(len(valid["labels"]),"supported"),groups[keep]))
    y=np.r_[valid["labels"],np.full(keep.sum(),-1)]
    y_region=np.full(len(y),-1)
    y_region[y>=0]=np.array(REGIONS)[y[y>=0]]
    y_region[group=="other_brain_plane"]=2
    target=np.stack([np.isin(group,["supported","maternal_cervix","other_brain_plane","breast","severe_blur"]),
                     np.isin(group,["supported","other_brain_plane","severe_blur"]),
                     group=="supported"],axis=1).astype(np.float32)
    masks=np.stack([np.ones(len(y),bool),target[:,0].astype(bool),target[:,1].astype(bool)],axis=1)
    weights=np.ones(len(y))
    weights[group=="other_brain_plane"]=7
    brain_valid=(y>=2)&(y<=4)
    weights[brain_valid&(valid_or_pad(valid["logits"].argmax(1),len(y))!=y)]=3
    return x,group,y,y_region,target,masks,weights,validation,cal


def valid_or_pad(x,n):
    return np.pad(x,(0,n-len(x)),constant_values=-1)


def fit(use_contrast):
    torch.manual_seed(104)
    x,group,y,region,target,mask,weights,val,cal=prepare()
    features,labels,regions,targets,masks=[torch.as_tensor(v,device="cuda") for v in (x,y,region,target,mask)]
    model=Hierarchy(features.shape[1]).cuda()
    opt=torch.optim.AdamW(model.parameters(),lr=.001)
    scaler=torch.amp.GradScaler("cuda")
    folder=ROOT/("hierarchy_contrastive" if use_contrast else "hierarchy")
    folder.mkdir(exist_ok=True)
    resume=folder/"last.pt"
    history=[]
    best=(-1.,-1.)
    if resume.exists():
        state=torch.load(resume,map_location="cpu",weights_only=True)
        model.load_state_dict(state["weights"])
        opt.load_state_dict(state["optimizer"])
        scaler.load_state_dict(state["scaler"])
        history=state["history"]
        best=tuple(state["best"])
    for epoch in range(len(history),16):
        model.train()
        index=torch.multinomial(torch.tensor(weights),len(weights),replacement=True).split(64)
        opt.zero_grad(set_to_none=True)
        for step,ids in enumerate(index):
            yy,rr=labels[ids],regions[ids]
            with torch.autocast("cuda",dtype=torch.float16):
                z,valid,fetal,area,brain,suitable=model(features[ids])
                binary=torch.stack([valid,fetal,suitable],1)
                loss=F.binary_cross_entropy_with_logits(binary[masks[ids]],targets[ids][masks[ids]])
                if (rr>=0).any():
                    loss+=F.cross_entropy(area,rr,ignore_index=-1)
                correct_brain=(yy>=2)&(yy<=4)
                if correct_brain.any():
                    loss+=F.cross_entropy(brain[correct_brain],yy[correct_brain]-2,label_smoothing=.03)
                if use_contrast:
                    tags=torch.where(yy>=0,yy,torch.where(rr==2,6,7))
                    loss+=.12*contrastive(z,tags)
            scaler.scale(loss/min(2,len(index)-(step//2)*2)).backward()
            if (step+1)%2==0 or step+1==len(index):
                scaler.step(opt)
                scaler.update()
                opt.zero_grad(set_to_none=True)
        prob,_=predict(model,val)
        pred=prob.argmax(1)
        cm=np.zeros((6,6),int)
        np.add.at(cm,(val["labels"],pred),1)
        metric=(float((2*cm.diagonal()/np.maximum(1,cm.sum(0)+cm.sum(1))).mean()),float((pred==val["labels"]).mean()))
        history.append({"epoch":epoch+1,"validation_macro_f1":metric[0],"validation_accuracy":metric[1]})
        if metric>best:
            best=metric
            save({"weights":model.state_dict(),"feature_size":features.shape[1],"validation":metric},folder/"best.pt")
        save({"weights":model.state_dict(),"optimizer":opt.state_dict(),"scaler":scaler.state_dict(),
              "history":history,"best":best},resume)
        if epoch-min(range(len(history)),key=lambda i:-history[i]["validation_macro_f1"])>=6:
            break
    (folder/"history.json").write_text(json.dumps(history,indent=2))
    return folder,best,int((group=="other_brain_plane").sum())


if __name__=="__main__":
    for mode in (False,True):
        print(fit(mode),flush=True)
