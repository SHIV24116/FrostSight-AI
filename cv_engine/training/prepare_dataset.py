"""Build a feature CSV from labelled original images.

Run from the project root with
    py -m cv_engine.training.prepare_dataset data/labels.csv data/features.csv

Example manifest (image paths are relative to the manifest)
    image,label,group_id,source,licence
    gate/001.jpg,light,gate_camera,gate_clip_01,team-owned

Use one group_id per camera, or per source video if the camera is unknown.
Keep each group together when splitting later. Reserve unknown for evaluation.
"""

import argparse
import csv
from collections import Counter
from pathlib import Path

import cv2

from cv_engine.config import EXTENDED_FEATURE_NAMES as FEATURE_NAMES, FRAME_SIZE
from cv_engine.visibility.feature_extractor import extract_features

_FIELDS = ("image", "label", "group_id", "source", "licence")
_LABELS = ("clear", "light", "moderate", "dense", "unknown")


def _read_manifest(manifest: Path) -> list[dict[str, str]]:
    """Check the annotations before spending time on image processing."""
    rows = []
    seen = set()
    with manifest.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if sorted(reader.fieldnames or []) != sorted(_FIELDS):
            raise ValueError(f"Expected exactly these columns: {', '.join(_FIELDS)}")

        for row in reader:
            location = f"{manifest} line {reader.line_num}"
            if None in row or any(not (row[key] or "").strip() for key in _FIELDS):
                raise ValueError(f"{location}: missing or extra values")

            row = {key: value.strip() for key, value in row.items()}
            row["label"] = row["label"].lower()
            if row["label"] not in _LABELS:
                raise ValueError(f"{location}: label must be one of {_LABELS}")

            image = (manifest.parent / row["image"]).resolve()
            if not image.is_file():
                raise FileNotFoundError(f"{location}: missing image {image}")
            if image in seen:
                raise ValueError(f"{location}: duplicate image path {image}")
            seen.add(image)
            rows.append(row)

    if not rows:
        raise ValueError("The manifest contains no images")
    return rows


def prepare_dataset(manifest: Path, output: Path) -> Counter[str]:
    """Write a new CSV and return label counts. Image paths stay manifest-relative."""
    if output.exists():
        raise FileExistsError(f"Choose a new output filename: {output}")

    rows = _read_manifest(manifest)
    for row in rows:
        image_path = manifest.parent / row["image"]
        frame = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError(f"Cannot decode image: {image_path}")

        # Match the live capture pipeline and measure before any enhancement.
        original = cv2.resize(frame, FRAME_SIZE)
        features = extract_features(original, extended=True)
        row.update({name: str(features[name]) for name in FEATURE_NAMES})

    # Write metadata separately from model inputs in a predictable column order.
    with output.open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=(*_FIELDS, *FEATURE_NAMES))
        writer.writeheader()
        writer.writerows(rows)

    return Counter(row["label"] for row in rows)


def main() -> None:
    """Provide a terminal command without running it on import."""
    parser = argparse.ArgumentParser(description="Extract fog features from labelled images.")
    parser.add_argument("manifest", type=Path, help="CSV of image labels and sources")
    parser.add_argument("output", type=Path, help="New feature CSV in an existing directory")
    args = parser.parse_args()

    try:
        counts = prepare_dataset(args.manifest, args.output)
    except (OSError, ValueError, csv.Error, cv2.error) as error:
        parser.error(str(error))

    print(f"Wrote {sum(counts.values())} rows to {args.output}")
    for label in _LABELS:
        print(f"{label}: {counts[label]}")


if __name__ == "__main__":
    main()
