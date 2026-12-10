"""Audit a frozen femur heatmap across matching source coordinates and external devices."""
import csv
from io import BytesIO, StringIO
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image
import tensorflow as tf

from score_phase3_ucl_femur import member_bytes
from train_phase3_landmarks import SIZE, development, errors

PRIOR=Path("data/phase2")
PHASE3=Path("data/phase3")
OUT=Path("data/phase4")


def external():
    with ZipFile(BytesIO((PRIOR/"biometry_directory.part").read_bytes())) as archive:
        members=archive.infolist()
    index={Path(i.filename).name:i for i in members if "/images/UCL/Femur/" in i.filename and not i.is_dir()}
    annotation=next(i for i in members if i.filename.endswith("/annotations/UCL/Femur.csv"))
    metadata=member_bytes(annotation,0,(PRIOR/"biometry_annotations.part").read_bytes())
    raw=(PHASE3/"ucl_femur.part").read_bytes()
    rejected={}
    views,points,scales,spacings=[],[],[],[]
    seen=set()
    for row in csv.DictReader(StringIO(metadata.decode("utf-8-sig"))):
        name=row["image_name"]
        if name not in index:
            continue
        try:
            spacing=float(row["px_to_mm_rate"])
        except ValueError:
            spacing=np.nan
        if not np.isfinite(spacing) or spacing<=0:
            rejected["no_calibration"]=rejected.get("no_calibration",0)+1
            continue
        shape=np.array([2*float(row["center_w"]),2*float(row["center_h"])])
        pair=np.array([[float(row[f"fl_{i}_x"]),float(row[f"fl_{i}_y"])] for i in (1,2)])
        with Image.open(BytesIO(member_bytes(index[name],590748227,raw))) as original:
            if not np.array_equal(original.size,shape) or not np.isfinite(pair).all() or (pair<0).any() or (pair>=shape).any():
                rejected["coordinate_mismatch"]=rejected.get("coordinate_mismatch",0)+1
                continue
            gray=original.convert("L")
            hash_=hashlib.sha256(str(gray.size).encode()+gray.tobytes()).digest()
            if hash_ in seen:
                rejected["duplicate"]=rejected.get("duplicate",0)+1
                continue
            seen.add(hash_)
            views.append(np.asarray(gray.resize((SIZE,SIZE),Image.Resampling.BILINEAR)))
        points.append(pair/shape)
        scales.append(shape*spacing)
        spacings.append(spacing)
    return np.stack(views)[...,None].astype(np.float32)/255,np.stack(points),np.stack(scales),np.array(spacings),rejected


def predict(model,images):
    logits=model.predict(images,batch_size=8,verbose=0)
    probabilities=tf.nn.softmax(logits,axis=-1).numpy()
    entropy=(-probabilities*np.log(probabilities.clip(1e-12))).sum(-1).max(1)
    i=logits.argmax(-1)
    coordinates=(np.stack([i%SIZE,i//SIZE],axis=-1)+.5)/SIZE
    return coordinates,entropy


def main():
    path=PHASE3/"fl_spatial_heatmap.keras"
    model=tf.keras.models.load_model(path,compile=False)
    _,(x,y,s)=development("Femur","fl")
    coord,entropy=predict(model,x)
    threshold=float(np.quantile(entropy,.9))
    freeze={"checkpoint_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "max_end_point_heatmap_entropy":threshold,"development":errors(coord,y,s),
            "scope":"Exploratory uncertainty gate. External UCL images reuse the Phase 3 source; no clinical acceptance."}
    (OUT/"fl_policy.json").write_text(json.dumps(freeze,indent=2))
    x,y,s,spacings,rejected=external()
    coord,entropy=predict(model,x)
    accepted=entropy<=threshold
    groups={}
    for name,filter_ in (("spacing_at_most_0.15_mm",spacings<=.15),("spacing_above_0.15_mm",spacings>.15)):
        if filter_.any():
            groups[name]=errors(coord[filter_],y[filter_],s[filter_])
    result={"external":errors(coord,y,s),"acceptance":float(accepted.mean()),
            "external_accepted":errors(coord[accepted],y[accepted],s[accepted]) if accepted.any() else None,
            "spacing_strata":groups,"excluded":rejected}
    (OUT/"fl_domain_audit.json").write_text(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
