"""Benchmark the opt-in research analysis on a public HC18 source frame."""
import argparse
import csv
from io import BytesIO
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import psutil
from PIL import Image
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, UltrasoundImageStorage, generate_uid


def frame(root):
    with (root/"hc18.csv").open() as source:
        row=next(item for item in csv.DictReader(source) if item["split"]=="validation")
    with Image.open(root/row["image"]) as scan:
        pixels=np.asarray(scan.convert("L"))
    meta=FileMetaDataset()
    meta.TransferSyntaxUID=ExplicitVRLittleEndian
    meta.MediaStorageSOPClassUID=UltrasoundImageStorage
    meta.MediaStorageSOPInstanceUID=generate_uid()
    dicom=FileDataset(None,{},file_meta=meta,preamble = b"\0"*128)
    dicom.SOPClassUID=meta.MediaStorageSOPClassUID
    dicom.SOPInstanceUID=meta.MediaStorageSOPInstanceUID
    dicom.Modality="US"
    dicom.Rows,dicom.Columns=pixels.shape
    dicom.SamplesPerPixel=1
    dicom.PhotometricInterpretation="MONOCHROME2"
    dicom.BitsAllocated=dicom.BitsStored=8
    dicom.HighBit=7
    dicom.PixelRepresentation=0
    region=Dataset()
    region.RegionSpatialFormat=region.RegionDataType=1
    region.PhysicalUnitsXDirection=region.PhysicalUnitsYDirection=3
    region.RegionLocationMinX0=region.RegionLocationMinY0=0
    region.RegionLocationMaxX1=dicom.Columns-1
    region.RegionLocationMaxY1=dicom.Rows-1
    region.PhysicalDeltaX=region.PhysicalDeltaY=float(row["spacing_mm"])/10
    dicom.SequenceOfUltrasoundRegions=[region]
    dicom.PixelData=pixels.tobytes()
    buffer=BytesIO()
    dicom.save_as(buffer,enforce_file_format=True)
    return buffer.getvalue(),row


def run(device,output,repeats,demo_frame=None):
    start=perf_counter()
    from pipeline import RadVerifyPipeline
    from modules.report_exports import pdf
    pipe=RadVerifyPipeline()
    startup=perf_counter()-start
    data,row=frame(Path("data/phase2"))
    if demo_frame is not None:
        demo_frame.write_bytes(data)
    observations=[]
    process = psutil.Process()
    for _ in range(repeats):
        scan=BytesIO(data)
        scan.name="public-hc18.dcm"
        start=perf_counter()
        result=pipe.process(scan,"Software benchmark fixture. The reported head circumference is 175 mm.",False,
                            research_mode=True,plane_reviewed=True,research_device=device)
        duration=(perf_counter()-start)*1000
        if not result["success"]:
            raise RuntimeError(result["errors"])
        begin=perf_counter()
        report=pdf(result)
        pdf_ms=(perf_counter()-begin)*1000
        classification=result["research"]["classification"]
        hc=result["research"]["hc"]
        observations.append({"total_ms":duration,"pdf_ms":pdf_ms,"classification_ms":classification.get("latency_ms"),
                             "classification_status":classification["status"],"device":classification.get("device"),
                             "classifier_checkpoint_access_ms":classification.get("checkpoint_access_ms"),
                             "segmenter_checkpoint_access_ms":hc.get("checkpoint_access_ms"),
                             "process_rss_mib":process.memory_info().rss / 2**20,
                             "process_peak_working_set_mib":getattr(process.memory_info(), "peak_wset", 0) / 2**20 or None,
                             "peak_cuda_allocated_mib":classification.get("peak_cuda_allocated_mib"),
                             "segmentation_ms":hc.get("latency_ms"),"hc_status":hc["status"],"hc_reason":hc["reason"],
                             "parsing_ms":result["stage_evidence"]["report_parsing"]["latency_ms"],
                             "verification_status":result["verification_results"]["measurement_comparisons"]["HC"]["finding_status"]})
        if not output.with_suffix(".pdf").exists():
            output.with_suffix(".pdf").write_bytes(report)
    warm=[row["total_ms"] for row in observations[1:]]
    output.write_text(json.dumps({"scope":"Actual public HC18 image, source-calibrated DICOM wrapper and synthetic report text",
           "source":row["image"],"startup_s":startup,"observations":observations,
           "warm_median_ms":float(np.median(warm)),"warm_p95_ms":float(np.percentile(warm,95))},indent=2))
    print(observations)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--device",choices=("auto","cpu"),required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--repeats",type=int,default=4)
    p.add_argument("--demo-frame", type=Path)
    args=p.parse_args()
    if args.repeats < 2:
        p.error("--repeats must include a cold and at least one warm observation")
    run(args.device,args.output,args.repeats,args.demo_frame)
