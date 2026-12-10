"""Freeze probability ensembles on validation and compare OOD scores."""
import argparse
import json
from pathlib import Path
from itertools import product

import matplotlib.pyplot as plt
import numpy as np
from scipy.special import softmax, logsumexp
from scipy.optimize import minimize_scalar
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix, f1_score,
                             roc_auc_score, roc_curve, precision_recall_curve)
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def load(name, fold):
    return dict(np.load(ROOT/"features"/name/f"{fold}.npz",allow_pickle=False))


def classification(y,p):
    pred=p.argmax(1)
    matrix=confusion_matrix(y,pred,labels=np.arange(p.shape[1]))
    true_positive=np.diag(matrix)
    precision=true_positive/np.maximum(1,matrix.sum(0))
    recall=true_positive/np.maximum(1,matrix.sum(1))
    return {"accuracy":accuracy_score(y,pred),
            "macro_f1":f1_score(y,pred,labels=np.unique(y),average="macro",zero_division=0),
            "precision":precision.tolist(),"recall":recall.tolist(),
            "f1":(2*precision*recall/np.maximum(1e-12,precision+recall)).tolist(),
            "confusion_matrix":matrix.tolist()}


def probabilities(data, tta):
    return softmax(data["views"],axis=-1).mean(1) if tta else softmax(data["logits"],axis=-1)


def optimize(paths):
    logits={key:load(key,"validation") for key in paths}
    labels=logits[paths[0]]["labels"]
    if any(not np.array_equal(data["paths"],logits[paths[0]]["paths"]) for data in logits.values()):
        raise ValueError("Validation case ordering differs")
    candidates={}
    best=(-1,-1)
    selection=None
    for name,data in logits.items():
        for tta in (False,True):
            p=probabilities(data,tta)
            result=classification(labels,p)
            candidates[f"{name}:{'tta' if tta else 'plain'}"]=result
            key=(result["macro_f1"],result["accuracy"])
            if key>best:
                best,selection=key,{"members":[name],"weights":[1.0],"tta":tta}
    base=["b0","v2s","convnext"]
    ensemble_curves={}
    for tta in (False,True):
        ps=np.stack([probabilities(logits[name],tta) for name in base])
        for a,b in product(range(11),repeat=2):
            c=10-a-b
            if c<0 or min(a,b,c)==10:
                continue
            w=np.array([a,b,c])/10
            p=np.einsum("j,jik->ik",w,ps)
            result=classification(labels,p)
            key=(result["macro_f1"],result["accuracy"])
            desc="tta" if tta else "plain"
            if desc not in ensemble_curves or key>ensemble_curves[desc][0]:
                ensemble_curves[desc]=(key,{**result,"weights":w.tolist()})
            if key>best:
                chosen=[(name,float(weight)) for name,weight in zip(base,w) if weight>0]
                best,selection=key,{"members":[n for n,_ in chosen],"weights":[v for _,v in chosen],"tta":tta}
    selection["validation_macro_f1"],selection["validation_accuracy"]=best
    def prediction(fold):
        batches=[load(name,fold) for name in selection["members"]]
        if any(not np.array_equal(batch["paths"],batches[0]["paths"]) for batch in batches):
            raise ValueError(f"{fold} case ordering differs")
        return sum(w*probabilities(batch,selection["tta"]) for w,batch in zip(selection["weights"],batches)),batches[0]
    cal,data=prediction("calibration")
    labels=data["labels"]
    score=np.log(cal.clip(1e-10))
    def nll(t):
        return float(-np.log(softmax(score/t,axis=1)[np.arange(len(labels)),labels].clip(1e-10)).mean())
    fit=minimize_scalar(nll,bounds=(.2,5),method="bounded")
    selection["temperature"]=float(fit.x)
    p,data=prediction("validation")
    (ROOT/"selection.json").write_text(json.dumps(selection,indent=2))
    errors=np.flatnonzero(p.argmax(1)!=data["labels"])
    np.savez_compressed(ROOT/"validation_errors.npz",paths=data["paths"][errors],labels=data["labels"][errors],
                        predictions=p.argmax(1)[errors],probabilities=p[errors],classes=data["classes"])
    return {"selection":selection,"individual_validation":candidates,
            "probability_ensembles":{k:v[1] for k,v in ensemble_curves.items()},
            "calibration_nll_before":nll(1),"calibration_nll_after":nll(fit.x)}


def gates():
    train,cal,dev=[load("v2s",fold) for fold in ("train","calibration","ood_dev")]
    mean=np.stack([train["features"][train["labels"]==i].mean(0) for i in range(6)])
    precision=LedoitWolf().fit(train["features"]-mean[train["labels"]]).precision_
    def normalize(a):
        return a/np.linalg.norm(a,axis=1,keepdims=True).clip(1e-10)
    nn=NearestNeighbors(n_neighbors=5,metric="cosine").fit(normalize(train["features"]))
    def scores(fold,data):
        logits=data["logits"]
        p=softmax(logits,axis=-1)
        residual=data["features"][:,None,:]-mean[None,:,:]
        member=np.stack([softmax(load(m,fold)["logits"],axis=-1) for m in ("b0","v2s","convnext")])
        entropy=lambda x: -(x*np.log(x.clip(1e-10))).sum(-1)
        return np.stack([1-p.max(1),entropy(p),-logsumexp(logits,axis=1),
                         np.einsum("nci,ij,ncj->nc",residual,precision,residual,optimize=True).min(1),
                         nn.kneighbors(normalize(data["features"]))[0].mean(1),
                         entropy(member.mean(0))-entropy(member).mean(0)],axis=1)
    score_names=["maximum_softmax","entropy","energy","mahalanobis","embedding_knn","ensemble_disagreement"]
    cal_scores,dev_scores=scores("calibration",cal),scores("ood_dev",dev)
    valid,suspect=train["quality"],dev["quality"]
    quality=make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced",max_iter=500)).fit(
        np.concatenate([valid,suspect]),np.r_[np.zeros(len(valid)),np.ones(len(suspect))])
    def base_features(fold,data):
        return np.c_[scores(fold,data),quality.predict_proba(data["quality"])[:,1]]
    valid_dev=base_features("validation",load("v2s","validation"))
    invalid=np.c_[dev_scores,quality.predict_proba(dev["quality"])[:,1]]
    combined=make_pipeline(StandardScaler(),LogisticRegression(class_weight="balanced",max_iter=500)).fit(
        np.concatenate((valid_dev,invalid)),np.r_[np.zeros(len(valid_dev)),np.ones(len(invalid))])
    def matrix(fold,data):
        values=base_features(fold,data)
        return np.c_[values,combined.predict_proba(values)[:,1]]
    names=score_names+["quality_logistic","combined_logistic"]
    val=np.c_[cal_scores,quality.predict_proba(cal["quality"])[:,1]]
    val=np.c_[val,combined.predict_proba(val)[:,1]]
    invalid=np.c_[invalid,combined.predict_proba(invalid)[:,1]]
    thresholds=np.quantile(val,.95,axis=0,method="higher")
    chosen=int(np.argmax((invalid>thresholds).mean(0)))
    (ROOT/"ood_frozen.json").write_text(json.dumps({"thresholds":dict(zip(names,thresholds)),
        "development_rejection":dict(zip(names,(invalid>thresholds).mean(0))),"selected":names[chosen]},indent=2))
    known,ood=load("v2s","historical"),load("v2s","ood_eval")
    x,z=matrix("historical",known),matrix("ood_eval",ood)
    y=np.r_[np.zeros(len(x)),np.ones(len(z))]
    results={}
    fig,axes=plt.subplots(1,2,figsize=(11,4.5))
    for idx,name in enumerate(names):
        score=np.r_[x[:,idx],z[:,idx]]
        fpr,tpr,_=roc_curve(y,score)
        prec,rec,_=precision_recall_curve(y,score)
        accepted=x[:,idx]<=thresholds[idx]
        predicted=known["logits"].argmax(1)
        results[name]={"auroc":roc_auc_score(y,score),"aupr":average_precision_score(y,score),
                       "fpr95":float(fpr[np.flatnonzero(tpr>=.95)[0]]),
                    "ood_rejection":float((z[:,idx]>thresholds[idx]).mean()),
                    "valid_acceptance":float(accepted.mean()),
                    "selective_accuracy":accuracy_score(known["labels"][accepted],predicted[accepted]) if accepted.any() else None,
                    "per_ood_group_rejection":{group:float((z[ood["labels"]==j,idx]>thresholds[idx]).mean())
                                               for j,group in enumerate(ood["classes"])}}
        axes[0].plot(fpr,tpr,label=name)
        axes[1].plot(rec,prec)
    axes[0].set(xlabel="False positive rate",ylabel="OOD recall")
    axes[1].set(xlabel="OOD recall",ylabel="Precision")
    axes[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(ROOT/"ood_curves.png",dpi=160)
    return {"selected_on_development":names[chosen],"known_historical_cases":len(x),"ood_evaluation_cases":len(z),
            "methods":results}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path("data/phase3"))
    parser.add_argument("--candidate",action="append",default=[])
    args=parser.parse_args()
    ROOT=args.root
    classification_result=optimize(["b0","v2s","convnext",*args.candidate])
    (ROOT/"classification_development.json").write_text(json.dumps(classification_result,indent=2))
    ood=gates()
    (ROOT/"ood_evaluation.json").write_text(json.dumps(ood,indent=2))
    print(json.dumps({"selection":classification_result["selection"],"ood":ood["selected_on_development"]},indent=2))
