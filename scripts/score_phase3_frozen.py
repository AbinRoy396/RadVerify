"""Evaluate a frozen ensemble on external images and the historical benchmark."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.special import softmax
from sklearn.metrics import classification_report, confusion_matrix

ROOT=Path("data/phase3")
CLASSES=json.loads(Path("data/phase2/core_prepared/labels.json").read_text())


def report(labels, probabilities):
    predictions=probabilities.argmax(1)
    correct=predictions==labels
    confidence=probabilities.max(1)
    bins=np.minimum((confidence*15).astype(int),14)
    calibration=[]
    for i in range(15):
        group=bins==i
        if group.any():
            calibration.append((float(confidence[group].mean()),float(correct[group].mean()),int(group.sum())))
    proportions=[abs(prob-acc)*n/len(correct) for prob,acc,n in calibration]
    present=np.unique(labels)
    matrix=confusion_matrix(labels,predictions,labels=np.arange(len(CLASSES)))
    per=classification_report(labels,predictions,labels=present,target_names=[CLASSES[i] for i in present],
                              output_dict=True,zero_division=0)
    rng=np.random.default_rng(42)
    boot=rng.choice(correct,(2000,len(correct)),replace=True).mean(1)
    return {"cases":len(correct),"accuracy":float(correct.mean()),"macro_f1":per["macro avg"]["f1-score"],
            "ece":sum(proportions),"reliability_bins":calibration,"confusion_matrix":matrix.tolist(),
            "per_class":{CLASSES[i]:per[CLASSES[i]] for i in present},
            "accuracy_ci95_image_bootstrap":np.quantile(boot,[.025,.975]).tolist()}


def score():
    selection=json.loads((ROOT/"selection.json").read_text())
    summary={}
    for cohort in ("historical","external"):
        parts=[np.load(ROOT/"final_features"/member/f"{cohort}.npz") for member in selection["members"]]
        if any(not np.array_equal(case["paths"],parts[0]["paths"]) for case in parts):
            raise ValueError("Cohort order differs across members")
        labels=np.array([CLASSES.index(parts[0]["classes"][i]) for i in parts[0]["labels"]])
        p=sum(weight*(softmax(case["views"],axis=-1).mean(1) if selection["tta"] else softmax(case["logits"],axis=-1))
              for weight,case in zip(selection["weights"],parts))
        p=softmax(np.log(p.clip(1e-10))/selection["temperature"],axis=-1)
        summary[cohort]=report(labels,p)
        summary[cohort]["ms_per_image_including_io"]=sum(float(case["latency_ms"]) for case in parts)
        summary[cohort]["peak_torch_allocated_mib"]=max(float(case["peak_mib"]) for case in parts)
        for case in parts:
            case.close()
    with np.load(ROOT/"final_features"/"v2s"/"external.npz") as prior:
        labels=np.array([CLASSES.index(prior["classes"][i]) for i in prior["labels"]])
        summary["phase2_external"]=report(labels,softmax(prior["logits"],axis=-1))
    summary["external_scope"]="Three author-labelled brain planes, image-level only; source supplies no patient identifiers."
    summary["historical_scope"]="The Phase 2 test fold is a historical benchmark."
    (ROOT/"frozen_classification_results.json").write_text(json.dumps(summary,indent=2))
    fig,ax=plt.subplots(figsize=(5,5))
    for key in ("historical","external"):
        values=np.asarray(summary[key]["reliability_bins"])
        ax.plot(values[:,0],values[:,1],marker="o",label=key)
    ax.plot([0,1],[0,1],"--",color="gray")
    ax.legend()
    ax.set(xlim=(0,1),ylim=(0,1),xlabel="Mean confidence",ylabel="Observed accuracy")
    fig.tight_layout()
    fig.savefig(ROOT/"classification_calibration.png",dpi=170)
    fig,axes=plt.subplots(1,2,figsize=(11,5))
    labels=["Abdomen","Femur","Cerebellum","Trans-thalamic","Ventricles","Four-chamber"]
    for name,ax in zip(("historical","external"),axes):
        matrix=np.asarray(summary[name]["confusion_matrix"])
        ax.imshow(matrix,cmap="Blues")
        for row,col in np.ndindex(matrix.shape):
            if matrix[row,col]:
                ax.text(col,row,str(matrix[row,col]),ha="center",va="center",
                        color="white" if matrix[row,col]>.45*matrix.max() else "#19283a")
        ax.set_xticks(range(6),labels,rotation=35,ha="right")
        ax.set_yticks(range(6),labels)
        ax.set(title=name.capitalize(),xlabel="Predicted",ylabel="Reference")
    fig.tight_layout()
    fig.savefig(ROOT/"classification_confusion.png",dpi=170)
    print({key:(summary[key]["accuracy"],summary[key]["macro_f1"]) for key in ("historical","external","phase2_external")})


if __name__=="__main__":
    score()
