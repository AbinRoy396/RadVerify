"""Estimate development-calibrated HC uncertainty and audit historical coverage."""
import json
from math import ceil
from pathlib import Path
import zlib

import matplotlib.pyplot as plt
import numpy as np
import tensorflow as tf

from audit_phase3_hc_selective import collect
from audit_phase3_hc import stats

OUT=Path("data/phase4")


def main():
    models=[tf.keras.models.load_model(Path("data/phase2")/name/"best.keras",compile=False)
            for name in ("hc18_unet","hc18_attention")]
    rows,_=collect("validation",models)
    def split(row):
        exam=Path(row[0]).stem.split("_")[0]
        return zlib.crc32(exam.encode())%2
    development=[row for row in rows if split(row)==0]
    calibration=[row for row in rows if split(row)==1]
    def scale(row):
        return 1+row[3]
    residuals=sorted(abs(row[2]-row[1])/scale(row) for row in calibration)
    q=residuals[min(len(residuals),ceil((len(residuals)+1)*.90))-1]
    cutoffs={str(coverage):float(np.quantile([row[3] for row in development],coverage))
             for coverage in (.65,.75,.85,.9,.95,1)}
    freeze={"calibrated_scale":float(q),"nominal_interval_coverage":.90,"cutoffs_mm":cutoffs,
            "heldout_calibration_cases":len(calibration),"threshold_development_cases":len(development),
            "scope":"Development source reused from Phase 3. Nominal interval coverage is exploratory."}
    (OUT/"hc_uncertainty_policy.json").write_text(json.dumps(freeze,indent=2))
    historic,total=collect("test",models)
    def measure(rows):
        result=stats([row[:3] for row in rows],total)
        result.update(interval_coverage=float(np.mean([abs(row[2]-row[1])<=q*scale(row) for row in rows])),
                      median_interval_width_mm=float(np.median([2*q*scale(row) for row in rows])))
        return result
    result={"ungated":measure(historic),"gates":{label:measure([r for r in historic if r[3]<=cutoff])
                                                          for label,cutoff in cutoffs.items()}}
    primary=json.loads(Path("data/phase3/hc_geometry_historical.json").read_text())
    result["ungated_primary_only_reference"]=primary["methods"][primary["selected"]]
    result["ungated_scope"]="The uncertainty analysis requires both model measurements and retains all 160 in the denominator."
    (OUT/"hc_uncertainty_results.json").write_text(json.dumps(result,indent=2))
    fig,ax=plt.subplots(figsize=(6,4))
    measures=[*result["gates"].values(),result["ungated"]]
    ax.plot([r["coverage"] for r in measures],[r["mae_mm"] for r in measures],"o-")
    ax.set(xlabel="Fraction of all historical frames measured",ylabel="HC MAE (mm)",
           title="HC selective measurement")
    ax.set_xlim(0,1.02)
    fig.tight_layout()
    fig.savefig(OUT/"hc_coverage_error.png",dpi=175)


if __name__=="__main__":
    main()
