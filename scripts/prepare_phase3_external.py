"""Reserve author-labelled external planes after excluding exact duplicate images."""
from collections import Counter
from io import BytesIO
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile
from PIL import Image

ROOT=Path("data/phase3")
SOURCES={
    "transcerebelos":("brain_cerebellum","143f80b012a71167b04961d11cfdc7fb"),
    "translamic":("brain_skull","d97a2f599dc15b220b161869ac20f6d6"),
    "transventricular":("brain_ventricles","090398f3ca4ea80b4949571ee8faff5d"),
}


def reserve():
    output=ROOT/"external_brain"
    output.mkdir(exist_ok=False)
    known={path.stem for path in Path("data/phase2/core_prepared").glob("*/*/*.png")}
    seen={}
    excluded=Counter()
    for name,(label,expected) in SOURCES.items():
        path=ROOT/f"{name}.zip"
        with path.open("rb") as handle:
            if hashlib.file_digest(handle,"md5").hexdigest()!=expected:
                raise ValueError(f"Publisher checksum mismatch for {name}")
        with ZipFile(path) as archive:
            for member in archive.namelist():
                if member.startswith("__MACOSX/") or "/images/" not in member.lower() or not member.lower().endswith((".jpg",".png",".jpeg")):
                    continue
                payload=archive.read(member)
                try:
                    with Image.open(BytesIO(payload)) as decoded:
                        rgb=decoded.convert("RGB")
                        digest=hashlib.sha256(str(rgb.size).encode()+rgb.tobytes()).hexdigest()
                except OSError:
                    excluded["invalid_decode"]+=1
                    continue
                if digest in known:
                    excluded["exact_duplicate_with_core"]+=1
                    continue
                if digest in seen:
                    excluded["external_duplicate"]+=1
                    if seen[digest][0]!=label:
                        seen[digest]=(None,None)
                    continue
                seen[digest]=(label,payload)
    counts=Counter()
    for digest,(label,payload) in seen.items():
        if label is None:
            continue
        folder=output/label
        folder.mkdir(exist_ok=True)
        with Image.open(BytesIO(payload)) as decoded:
            decoded.convert("RGB").save(folder/f"{digest}.png")
        counts[label]+=1
    report={"counts":dict(counts),"excluded":dict(excluded),
            "grouping":"Image-level external evaluation. The source does not provide patient identifiers.",
            "doi":"10.5281/zenodo.14093338"}
    (ROOT/"external_brain_manifest.json").write_text(json.dumps(report,indent=2))
    return report


if __name__=="__main__":
    print(reserve())
