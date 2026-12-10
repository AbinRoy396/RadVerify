"""Prepare a development subset from completely downloaded and CRC-checked ZIP members."""
import binascii
import csv
from io import BytesIO
from pathlib import Path
import struct
import zlib
from zipfile import ZipFile

from prepare_phase2_planes import BRAIN, PLANES, audit_partition, file_rows, pixel_hash
from prepare_research_dataset import prepare


def development(root):
    offset = 2087487562
    block = 24 * 1024**2
    target = root / "fetal_dev_source"
    target.mkdir(exist_ok=True)
    directory = ZipFile(BytesIO((root / "fetal_directory.part").read_bytes()))
    names = {Path(member.filename).stem: member for member in directory.infolist()
             if member.filename.endswith(".png")}
    cached = {int(path.stem): path for path in (root / "fetal_parts").glob("*.part")
              if path.stat().st_size == block}
    with ZipFile(root / "FOCUS-dataset.zip") as focus:
        four_chamber = {pixel_hash(focus.read(name)) for name in focus.namelist()
                        if "/images/" in name and name.endswith(".png")}
    rows = []
    source_metadata = file_rows(root / "fetal_original_metadata.csv", ";")
    test_patients = {row["Patient_num"] for row in source_metadata if row["Train"] == "0"}
    for row in source_metadata:
        if row["Train"] != "1" or row["Patient_num"] in test_patients:
            continue
        plane = row["Plane"]
        label = BRAIN.get(row["Brain_plane"]) if plane == "Fetal brain" else PLANES.get(plane)
        if label is None and plane != "Fetal thorax":
            continue
        name = row["Image_name"]
        member = names[name]
        start = member.header_offset + offset
        start_of_block = start // block * block
        if start_of_block not in cached:
            continue
        with cached[start_of_block].open("rb") as handle:
            handle.seek(start - start_of_block)
            header = handle.read(30)
            if len(header) < 30 or header[:4] != b"PK\x03\x04":
                continue
            name_len, extra_len = struct.unpack_from("<HH", header, 26)
            handle.seek(name_len + extra_len, 1)
            payload = handle.read(member.compress_size)
        if len(payload) != member.compress_size:
            continue
        if member.compress_type == 8:
            payload = zlib.decompress(payload, -15)
        if binascii.crc32(payload) != member.CRC:
            raise ValueError("Downloaded ZIP member checksum differs")
        if label is None:
            if pixel_hash(payload) not in four_chamber:
                continue
            label = "heart_four_chamber_view"
        path = target / f"{name}.png"
        path.write_bytes(payload)
        rows.append({"image": path.relative_to(root).as_posix(),
                     "patient": f'fetalplanes/{row["Patient_num"]}', "split": "train", "label": label})
    audit_partition(rows)
    manifest = root / "core_dev.csv"
    with manifest.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=("image", "patient", "split", "label"))
        writer.writeheader()
        writer.writerows(rows)
    return prepare(manifest, root, root / "core_dev_prepared",
                   exclude_cross_split_duplicates=True, required_splits=("train", "validation"))


if __name__ == "__main__":
    import sys
    print(development(Path(sys.argv[1])))
