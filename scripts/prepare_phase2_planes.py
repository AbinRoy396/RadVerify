"""Build audited datasets from the original fetal plane metadata."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

from prepare_research_dataset import prepare


PLANES = {
    "Fetal abdomen": "biometry_abdomen",
    "Fetal femur": "biometry_femur",
}
BRAIN = {
    "Trans-cerebellum": "brain_cerebellum",
    "Trans-thalamic": "brain_skull",
    "Trans-ventricular": "brain_ventricles",
}


def audit_partition(rows):
    memberships = {}
    for row in rows:
        if memberships.setdefault(row["patient"], row["split"]) != row["split"]:
            raise ValueError("Official source puts a patient in both partitions")
    for row in rows:
        if row["split"] == "train":
            value = hashlib.sha256(row["patient"].encode()).digest()[0]
            row["split"] = "validation" if value < 46 else "calibration" if value < 72 else "train"


def file_rows(path, delimiter):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return [{key.strip(): value.strip() for key, value in row.items()}
                for row in csv.DictReader(handle, delimiter=delimiter)]


def african(root):
    dataset = root / "Zenodo_dataset"
    metadata = next(dataset.rglob("African_planes_database.csv"))
    images = {path.stem: path for path in dataset.rglob("*.png")}
    labels = {**PLANES, "Fetal brain": "fetal_brain_unspecified",
              "Fetal thorax": "fetal_thorax_unspecified"}
    return [{
        "image": images[row["Filename"]].relative_to(root).as_posix(),
        "patient": f'africa/{row["Center"]}/{row["Patient_num"]}',
        "split": "train" if row["Train"] == "1" else "test",
        "label": labels[row["Plane"]],
    } for row in file_rows(metadata, ",")]


def pixel_hash(contents):
    with Image.open(io.BytesIO(contents)) as image:
        image = image.convert("L")
        return hashlib.sha256(str(image.size).encode() + image.tobytes()).digest()


def core(root):
    with ZipFile(root / "FOCUS-dataset.zip") as focus:
        confirmed = {pixel_hash(focus.read(name)) for name in focus.namelist() if "/images/" in name and name.endswith(".png")}
    target = root / "fetal_original"
    target.mkdir(exist_ok=True)
    rows = []
    official = root / "FETAL_PLANES_PARALLEL.zip"
    if not official.is_file():
        official = root / "FETAL_PLANES_ZENODO.zip"
    with official.open("rb") as handle:
        if hashlib.file_digest(handle, "md5").hexdigest() != "2a5fcc2cefb789bcc0f6c1f73e0ea43f":
            raise ValueError("Fetal Planes DB checksum does not match the official archive")
    with ZipFile(official) as dataset:
        metadata = next(name for name in dataset.namelist() if name.endswith("FETAL_PLANES_DB_data.csv"))
        images = {Path(name).stem: name for name in dataset.namelist() if name.endswith(".png")}
        reader = csv.DictReader(io.StringIO(dataset.read(metadata).decode("utf-8-sig")), delimiter=";")
        for row in reader:
            row = {key.strip(): value.strip() for key, value in row.items()}
            label = BRAIN.get(row["Brain_plane"]) if row["Plane"] == "Fetal brain" else PLANES.get(row["Plane"])
            if label is None and row["Plane"] != "Fetal thorax":
                continue
            name = row["Image_name"]
            image = dataset.read(images[name])
            if label is None:
                if pixel_hash(image) not in confirmed:
                    continue
                label = "heart_four_chamber_view"
            path = target / (Path(name).name + ".png")
            path.write_bytes(image)
            rows.append({"image": path.relative_to(root).as_posix(),
                         "patient": f'fetalplanes/{row["Patient_num"]}',
                         "split": "train" if row["Train"] == "1" else "test",
                         "label": label})
    if not any(row["label"] == "heart_four_chamber_view" for row in rows):
        raise ValueError("FOCUS images could not be linked to official patient IDs by decoded-pixel equality")
    return rows


def reserve_ood(root):
    """Reserve one image per patient and non-target plane from the publisher's test metadata."""
    from collections import Counter

    output = root / "fetal_ood" / "test"
    output.mkdir(parents=True, exist_ok=False)
    labels = {"Maternal cervix": "maternal_cervix", "Other": "other_plane"}
    keys = set()
    duplicates = set()
    counts = Counter()
    with ZipFile(root / "FETAL_PLANES_PARALLEL.zip") as archive:
        label_file = next(name for name in archive.namelist() if name.endswith("FETAL_PLANES_DB_data.csv"))
        images = {Path(name).stem: name for name in archive.namelist() if name.endswith(".png")}
        reader = csv.DictReader(io.StringIO(archive.read(label_file).decode("utf-8-sig")), delimiter=";")
        for record in reader:
            row = {key.strip(): value.strip() for key, value in record.items()}
            label = labels.get(row["Plane"])
            key = (label, row["Patient_num"])
            if label is None or row["Train"] != "0" or key in keys or counts[label] >= 150:
                continue
            name = row["Image_name"]
            payload = archive.read(images[name])
            digest = pixel_hash(payload)
            if digest in duplicates:
                continue
            duplicates.add(digest)
            folder = output / label
            folder.mkdir(exist_ok=True)
            (folder / (name + ".png")).write_bytes(payload)
            keys.add(key)
            counts[label] += 1
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("source", choices=("african", "core", "ood"))
    args = parser.parse_args()
    if args.source == "ood":
        print(reserve_ood(args.root))
        raise SystemExit(0)
    rows = (african if args.source == "african" else core)(args.root)
    audit_partition(rows)
    manifest = args.root / f"{args.source}.csv"
    with manifest.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["image", "patient", "split", "label"])
        writer.writeheader()
        writer.writerows(rows)
    print(prepare(manifest, args.root, args.root / f"{args.source}_prepared", exclude_cross_split_duplicates=True))
