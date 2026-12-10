"""Score the frozen FL development winner on the separately sourced UCL images."""
import binascii
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
import struct
from zipfile import ZipFile
import zlib

import numpy as np
from PIL import Image
import tensorflow as tf

from train_phase3_landmarks import SIZE, errors


def member_bytes(info, archive_offset, raw):
    position=info.header_offset+1585541953-archive_offset
    if raw[position:position+4]!=b"PK\x03\x04":
        raise ValueError("ZIP local header missing")
    names,extras=struct.unpack_from("<HH",raw,position+26)
    start=position+30+names+extras
    data=raw[start:start+info.compress_size]
    data=zlib.decompress(data,-15) if info.compress_type==8 else data
    if binascii.crc32(data)!=info.CRC:
        raise ValueError("Publisher ZIP member CRC differs")
    return data


def main():
    prior,root=Path("data/phase2"),Path("data/phase3")
    with ZipFile(BytesIO((prior/"biometry_directory.part").read_bytes())) as archive:
        listing=archive.infolist()
    annotations=next(i for i in listing if i.filename.endswith("/annotations/UCL/Femur.csv"))
    metadata=member_bytes(annotations,0,(prior/"biometry_annotations.part").read_bytes())
    lookup={Path(i.filename).name:i for i in listing if "/images/UCL/Femur/" in i.filename
            and i.filename.lower().endswith((".jpg",".jpeg",".png"))}
    raw=(root/"ucl_femur.part").read_bytes()
    cases,unverifiable=[],0
    seen=set()
    for row in csv.DictReader(StringIO(metadata.decode("utf-8-sig"))):
        name=row["image_name"]
        if name not in lookup or name in seen:
            continue
        seen.add(name)
        try:
            pixel_mm=float(row["px_to_mm_rate"])
            points=np.array([[float(row[f"fl_{index}_x"]),float(row[f"fl_{index}_y"])] for index in (1,2)])
            if pixel_mm<=0 or not np.isfinite([pixel_mm,*points.ravel()]).all():
                raise ValueError("Invalid spacing or points")
        except ValueError:
            unverifiable+=1
            continue
        with Image.open(BytesIO(member_bytes(lookup[name],590748227,raw))) as scan:
            dimensions=np.array(scan.size)
            if (not np.array_equal(dimensions,[float(row["center_w"])*2,float(row["center_h"])*2])
                    or np.any(points<0) or np.any(points>=dimensions)):
                unverifiable+=1
                continue
            processed=np.asarray(scan.convert("L").resize((SIZE,SIZE),Image.Resampling.BILINEAR))
        cases.append((processed,points/dimensions,dimensions*pixel_mm))
    val=json.loads((root/"fl_development.json").read_text())
    winner=min(val,key=lambda name:val[name]["mae_mm"])
    model=tf.keras.models.load_model(root/f"fl_{winner}.keras",compile=False)
    inputs,ref,scale=map(np.stack,zip(*cases))
    prediction=model.predict(inputs[...,None].astype(np.float32)/255,batch_size=8,verbose=0)
    if winner=="spatial_heatmap":
        index=prediction.argmax(-1)
        prediction=(np.stack((index%SIZE,index//SIZE),axis=-1)+.5)/SIZE
    result={"model":winner,"scope":"External UCL images; no patient grouping claim.",
            "reference_unverifiable":unverifiable,**errors(prediction,ref,scale)}
    (root/"fl_external.json").write_text(json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    main()
