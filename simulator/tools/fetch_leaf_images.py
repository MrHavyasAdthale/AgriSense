"""Fills sample_images/ with real leaf photos for the simulated pest camera.

Sources (both free, both need attribution, see datasets/manifest.csv):
  - mohanty/PlantVillage  (CC BY-SA 3.0)  lab photos, 14 crops, 26 diseases
  - geraldmc/plantdoc-full (CC BY 4.0)    real field photos, harder for the model

Images are streamed from Hugging Face, so the full 2 GB dataset is not
downloaded. They are saved under sample_images/healthy/ and
sample_images/diseased/ with the true label in labels.csv, and are git-ignored.

Usage (from simulator/):
  pip install datasets pillow
  python tools/fetch_leaf_images.py --per-class 3 --crops tomato potato pepper
"""
from __future__ import annotations

import argparse
import csv
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "sample_images"

SOURCES = {
    "plantvillage": {
        "repo": "mohanty/PlantVillage", "config": "color", "split": "test",
        "prefix": "pv", "license": "CC BY-SA 3.0",
    },
    "plantdoc": {
        "repo": "geraldmc/plantdoc-full", "config": None, "split": "train",
        "prefix": "pd", "license": "CC BY 4.0",
    },
}


@dataclass
class Picked:
    subfolder: str  # healthy / diseased
    filename: str
    label: str
    crop: str
    image: object
    source: str


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def row_label(row: dict) -> tuple[str, str, bool]:
    """Returns (label, crop, is_healthy) for a PlantVillage or PlantDoc row."""
    if "class_label" in row:  # PlantDoc
        label = str(row["class_label"])
        crop = str(row.get("host") or label.split()[0])
        healthy = bool(row.get("is_healthy", "healthy" in label.lower()))
        return label, crop, healthy
    label = str(row["label"])  # PlantVillage, e.g. "Tomato___Early_blight"
    crop = str(row.get("crop") or label.split("___")[0])
    return label, crop, "healthy" in label.lower()


def select(rows: Iterable[dict], source: str, per_class: int, crops: set[str] | None,
           max_scan: int = 50_000) -> Iterator[Picked]:
    counts: Counter[str] = Counter()
    prefix = SOURCES[source]["prefix"]
    for i, row in enumerate(rows):
        if i >= max_scan:
            break
        label, crop, healthy = row_label(row)
        if crops and not any(c in crop.lower() for c in crops):
            continue
        if counts[label] >= per_class:
            continue
        counts[label] += 1
        yield Picked(
            subfolder="healthy" if healthy else "diseased",
            filename=f"{prefix}_{slug(label)}_{counts[label]}.jpg",
            label=label, crop=crop, image=row["image"], source=source,
        )


def save(picks: Iterable[Picked], out_dir: Path) -> int:
    labels_file = out_dir / "labels.csv"
    new_file = not labels_file.exists()
    n = 0
    with labels_file.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["file", "label", "crop", "source", "license"])
        for p in picks:
            folder = out_dir / p.subfolder
            folder.mkdir(parents=True, exist_ok=True)
            p.image.convert("RGB").save(folder / p.filename, "JPEG", quality=88)
            writer.writerow([f"{p.subfolder}/{p.filename}", p.label, p.crop, SOURCES[p.source]["repo"],
                             SOURCES[p.source]["license"]])
            n += 1
    return n


def stream(source: str):
    from datasets import load_dataset

    s = SOURCES[source]
    args = (s["repo"], s["config"]) if s["config"] else (s["repo"],)
    return load_dataset(*args, split=s["split"], streaming=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sources", nargs="+", choices=list(SOURCES), default=list(SOURCES))
    parser.add_argument("--per-class", type=int, default=3)
    parser.add_argument("--crops", nargs="*", help="Only these crops, e.g. tomato potato pepper")
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    args = parser.parse_args()

    crops = {c.lower() for c in args.crops} if args.crops else None
    total = 0
    for source in args.sources:
        n = save(select(stream(source), source, args.per_class, crops), args.out)
        print(f"{source}: saved {n} images")
        total += n
    print(f"Done: {total} images in {args.out} (labels in labels.csv)")


if __name__ == "__main__":
    main()
