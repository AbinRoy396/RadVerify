"""Freeze the development-selected hierarchy and evaluate subtype-specific rejection."""
import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import torch

from train_phase4_hierarchy import Hierarchy, SOURCE, ROOT, predict, read


def classification(probabilities, labels):
    predicted=probabilities.argmax(1)
    return {"n":len(labels),"accuracy":float((predicted==labels).mean()),
            "per_class_recall":{int(k):float((predicted[labels==k]==k).mean()) for k in np.unique(labels)}}


def main():
    paths=[ROOT/name/"best.pt" for name in ("hierarchy","hierarchy_contrastive")]
    records=[torch.load(path,map_location="cpu",weights_only=True) for path in paths]
    idx=max(range(len(records)),key=lambda i:tuple(records[i]["validation"]))
    selected=records[idx]
    model=Hierarchy(selected["feature_size"]).cuda()
    model.load_state_dict(selected["weights"])
    known=read("calibration")
    _,health=predict(model,known)
    predicted_plane=predict(model,known)[0].argmax(1)
    scores=health.min(1)
    cutoff=float(np.quantile(scores,.05,method="lower"))
    thresholds={}
    for label in range(6):
        local=scores[predicted_plane==label]
        thresholds[label]=float(np.quantile(local,.05,method="lower")) if len(local)>=35 else cutoff
    freeze={"checkpoint":str(paths[idx]),"sha256":hashlib.sha256(paths[idx].read_bytes()).hexdigest(),
            "encoder_sha256":hashlib.sha256(Path("data/phase2/torch_v2s/best.pt").read_bytes()).hexdigest(),
            "model_versions":[{"path":str(path),"validation":list(r["validation"])} for path,r in zip(paths,records)],
            "preprocessing":"Phase 3 grayscale 224-pixel base features",
            "criteria":"Quantile on known calibration to target 95% acceptance. Class-specific cutoffs require 35 calibration examples; historical results are descriptive.",
            "global_cutoff":cutoff,"class_cutoffs":thresholds,
            "acceptance":"No automatic promotion. Evidence must have external subgroup validation."}
    (ROOT/"hierarchy_frozen.json").write_text(json.dumps(freeze,indent=2))
    def inference(data):
        probabilities,stages=predict(model,data)
        predicted=probabilities.argmax(1)
        return probabilities,stages.min(1)>=np.array([thresholds[k] for k in predicted])
    historic=read("historical")
    begin=perf_counter()
    p,accepted=inference(historic)
    latency=(perf_counter()-begin)*1000/len(p)
    ood=read("ood_eval")
    _,valid=inference(ood)
    groups=ood["classes"][ood["labels"]]
    near=groups=="other_brain_plane"
    far=np.isin(groups,["pneumonia","breast","fashion"])
    ext_path=Path("data/phase3/final_features/v2s/external.npz")
    with np.load(ext_path) as archive:
        ext={name:archive[name] for name in ("features","logits","labels","classes")}
    desired=read("train")["classes"].tolist()
    labels=np.array([desired.index(ext["classes"][label]) for label in ext["labels"]])
    external,external_in=inference(ext)
    result={"historical":classification(p,historic["labels"]),
            "historical_valid_acceptance":float(accepted.mean()),
            "historical_selective_accuracy":float((p.argmax(1)[accepted]==historic["labels"][accepted]).mean()),
            "near_ood":{"n":int(near.sum()),"rejection":float((~valid[near]).mean())},
            "far_ood":{"n":int(far.sum()),"rejection":float((~valid[far]).mean())},
            "ood_per_group":{group:{"n":int((groups==group).sum()),"rejection":float((~valid[groups==group]).mean())}
                             for group in np.unique(groups)},
            "external_brain_historical":classification(external,labels),
            "external_brain_acceptance":float(external_in.mean()),
            "head_ms_per_image_excludes_encoder":latency}
    (ROOT/"hierarchy_results.json").write_text(json.dumps(result,indent=2))
    print(result,flush=True)


if __name__=="__main__":
    main()
