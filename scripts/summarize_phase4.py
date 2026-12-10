"""Summarize fixed Phase 4 comparisons with grouped historical intervals."""
import csv
import json
import hashlib
from pathlib import Path

import numpy as np
import torch
from PIL import Image

from train_phase4_hierarchy import ROOT, Hierarchy, read, predict


def interval(outcomes, groups):
    _, inv=np.unique(groups,return_inverse=True)
    totals=np.bincount(inv)
    correct=np.bincount(inv,weights=outcomes)
    rng=np.random.default_rng(42)
    picks=rng.integers(0,len(totals),size=(2000,len(totals)))
    estimates=correct[picks].sum(axis=1)/totals[picks].sum(axis=1)
    return np.quantile(estimates,[.025,.975]).tolist(),len(totals)


def metrics(p,y):
    pred=p.argmax(1)
    matrix=np.zeros((6,6),int)
    np.add.at(matrix,(y,pred),1)
    conf=p.max(1)
    correct=pred==y
    bins=np.minimum((conf*15).astype(int),14)
    ece=sum((bins==i).mean()*abs(conf[bins==i].mean()-correct[bins==i].mean())
            for i in range(15) if (bins==i).any())
    return {"macro_f1":float((2*matrix.diagonal()/np.maximum(1,matrix.sum(0)+matrix.sum(1))).mean()),
            "ece_15_bins_uncalibrated":float(ece),"confusion_matrix":matrix.tolist()}


def main():
    saved=json.loads((ROOT/"hierarchy_frozen.json").read_text())
    state=torch.load(saved["checkpoint"],map_location="cpu",weights_only=True)
    model=Hierarchy(state["feature_size"]).cuda()
    model.load_state_dict(state["weights"])
    data=read("historical")
    p,_=predict(model,data)
    root=Path("data/phase2")
    groups={}
    with (root/"core.csv").open() as handle:
        for row in csv.DictReader(handle):
            if row["split"]!="test":
                continue
            with Image.open(root/row["image"]) as source:
                rgb=source.convert("RGB")
                key=hashlib.sha256(str(rgb.size).encode()+rgb.tobytes()).hexdigest()
            prior=groups.setdefault(key,row["patient"])
            if prior!=row["patient"]:
                groups[key]=None
    patients=[groups.get(Path(path).stem) for path in data["paths"]]
    valid=np.array([patient is not None for patient in patients])
    report=metrics(p,data["labels"])
    report["patient_bootstrap_subset_n"]=int(valid.sum())
    report["patient_bootstrap_excluded_ambiguous_n"]=int((~valid).sum())
    report["historical_accuracy_ci95"],report["patients"]=interval((p.argmax(1)==data["labels"])[valid],np.asarray(patients,dtype=object)[valid])
    base=json.loads(Path("data/phase3/ood_evaluation.json").read_text())["methods"]
    comparisons={}
    for name in ("maximum_softmax","energy","mahalanobis","embedding_knn","combined_logistic"):
        v=base[name]
        comparisons[name]={"near":v["per_ood_group_rejection"]["other_brain_plane"],
                           "far":float(np.mean([v["per_ood_group_rejection"][k] for k in ("breast","pneumonia","fashion")])),
                           "known_acceptance":v["valid_acceptance"]}
    hierarchy=json.loads((ROOT/"hierarchy_results.json").read_text())
    comparisons["hierarchy"]={"near":hierarchy["near_ood"]["rejection"],"far":hierarchy["far_ood"]["rejection"],
                              "known_acceptance":hierarchy["historical_valid_acceptance"]}
    report["retrospective_ood_comparison"]=comparisons
    ood=read("ood_eval")
    near=ood["classes"][ood["labels"]]=="other_brain_plane"
    pred,q=predict(model,ood)
    cut=np.array([saved["class_cutoffs"][str(k)] for k in pred.argmax(1)])
    patient_ids=[Path(path).stem.split("_")[0] for path in ood["paths"][near]]
    report["near_ood_ci95"],report["near_ood_patients"]=interval((q.min(1)<cut)[near],patient_ids)
    (ROOT/"hierarchy_comparison.json").write_text(json.dumps(report,indent=2))
    print(report,flush=True)


if __name__=="__main__":
    main()
