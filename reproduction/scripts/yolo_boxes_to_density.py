#!/usr/bin/env python3
"""Convert a Roboflow YOLO-det export (boxes) into MobileCount ProcessedData.

Each box becomes one point at the box center. A Gaussian density map is written
as CSV (same layout as scripts/prepare_shanghaitech.py). Images are resized so
H and W are multiples of 16.

Expected --src layouts (any one works):

  DIIF / Zenodo:
    src/images/{train,val,test}/*.jpg
    src/labels/{train,val,test}/*.txt

  Roboflow YOLOv8:
    src/train/images/*.jpg  +  src/train/labels/*.txt
    src/valid/...           +  src/test/...

  Flat split folders:
    src/train/*.jpg  +  src/train/*.txt

YOLO line:  class  cx  cy  w  h   (all normalized to 0-1)

Example (Windows):

  python scripts/yolo_boxes_to_density.py ^
    --src E:\\bishe_light_data\\wood\\annotated_dataset ^
    --dst E:\\bishe_light_data\\wood\\ProcessedData\\wood_log_counting

Default sigma is 0.15 * min(box_w, box_h) in pixels (clamped 2..40), which
follows log diameter. Use --sigma 15 for a fixed kernel like ShanghaiTech B.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from scipy.ndimage import gaussian_filter

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
SPLIT_ALIASES = {
    "train": "train",
    "valid": "val",
    "val": "val",
    "test": "test",
}


def parse_yolo_label(txt_path: Path) -> list[tuple[float, float, float, float]]:
    """Return list of (cx, cy, w, h) in normalized coordinates."""
    boxes: list[tuple[float, float, float, float]] = []
    if not txt_path.is_file():
        return boxes
    for raw in txt_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 5:
            continue
        _, cx, cy, w, h = parts[:5]
        boxes.append((float(cx), float(cy), float(w), float(h)))
    return boxes


def find_label(label_dir: Path, stem: str) -> Path | None:
    candidate = label_dir / f"{stem}.txt"
    return candidate if candidate.is_file() else None


def iter_split_pairs(img_dir: Path, label_dir: Path) -> list[tuple[Path, Path | None]]:
    images = sorted(p for p in img_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
    return [(img, find_label(label_dir, img.stem)) for img in images]


def discover_splits(src: Path) -> list[tuple[str, Path, Path]]:
    """Return (output_split_name, image_dir, label_dir)."""
    splits: list[tuple[str, Path, Path]] = []
    images_root = src / "images"
    labels_root = src / "labels"
    if images_root.is_dir():
        for name in ("train", "val", "valid", "test"):
            img_dir = images_root / name
            if not img_dir.is_dir():
                continue
            label_dir = labels_root / name
            splits.append((SPLIT_ALIASES[name], img_dir, label_dir))
        if splits:
            return splits
    for name in ("train", "valid", "val", "test"):
        split_dir = src / name
        if not split_dir.is_dir():
            continue
        img_dir = split_dir / "images" if (split_dir / "images").is_dir() else split_dir
        label_dir = split_dir / "labels" if (split_dir / "labels").is_dir() else split_dir
        splits.append((SPLIT_ALIASES[name], img_dir, label_dir))
    return splits


def density_from_boxes(
    boxes: list[tuple[float, float, float, float]],
    h: int,
    w: int,
    *,
    sigma_mode: str,
    fixed_sigma: float,
    sigma_ratio: float,
    sigma_min: float,
    sigma_max: float,
) -> tuple[np.ndarray, list[dict]]:
    den = np.zeros((h, w), dtype=np.float32)
    meta: list[dict] = []
    for cx_n, cy_n, bw_n, bh_n in boxes:
        x = cx_n * w
        y = cy_n * h
        bw = bw_n * w
        bh = bh_n * h
        if sigma_mode == "fixed":
            sigma = fixed_sigma
        else:
            sigma = float(np.clip(sigma_ratio * min(bw, bh), sigma_min, sigma_max))
        ix, iy = int(round(x)), int(round(y))
        if 0 <= ix < w and 0 <= iy < h:
            blob = np.zeros((h, w), dtype=np.float32)
            blob[iy, ix] = 1.0
            den += gaussian_filter(blob, sigma=sigma, mode="constant")
        meta.append({"x": x, "y": y, "box_w": bw, "box_h": bh, "sigma": sigma})
    return den, meta


def process_split(
    img_dir: Path,
    label_dir: Path,
    dst_split: Path,
    *,
    sigma_mode: str,
    fixed_sigma: float,
    sigma_ratio: float,
    sigma_min: float,
    sigma_max: float,
) -> dict:
    out_img = dst_split / "img"
    out_den = dst_split / "den"
    out_pts = dst_split / "points"
    out_img.mkdir(parents=True, exist_ok=True)
    out_den.mkdir(parents=True, exist_ok=True)
    out_pts.mkdir(parents=True, exist_ok=True)

    n_img = 0
    n_pts = 0
    missing_labels = 0
    for img_path, label_path in iter_split_pairs(img_dir, label_dir):
        img = Image.open(img_path)
        if img.mode != "RGB":
            img = img.convert("RGB")
        wd, ht = img.size
        dst_wd, dst_ht = max(16, wd // 16 * 16), max(16, ht // 16 * 16)
        img = img.resize((dst_wd, dst_ht), Image.BILINEAR)

        boxes = parse_yolo_label(label_path) if label_path else []
        if label_path is None:
            missing_labels += 1

        den, meta = density_from_boxes(
            boxes,
            dst_ht,
            dst_wd,
            sigma_mode=sigma_mode,
            fixed_sigma=fixed_sigma,
            sigma_ratio=sigma_ratio,
            sigma_min=sigma_min,
            sigma_max=sigma_max,
        )

        stem = img_path.stem
        img.save(out_img / f"{stem}.jpg", quality=95)
        pd.DataFrame(den).to_csv(out_den / f"{stem}.csv", header=False, index=False)
        (out_pts / f"{stem}.json").write_text(
            json.dumps({"count": len(meta), "points": meta}, indent=2),
            encoding="utf-8",
        )
        n_img += 1
        n_pts += len(meta)
        if n_img % 20 == 0:
            print(f"  {dst_split.name}: {n_img} images", flush=True)

    summary = {
        "images": n_img,
        "points": n_pts,
        "missing_labels": missing_labels,
        "mean_count": (n_pts / n_img) if n_img else 0.0,
    }
    print(
        f"== {dst_split.name}: images={n_img} points={n_pts} "
        f"missing_labels={missing_labels} mean_count={summary['mean_count']:.1f}",
        flush=True,
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="YOLO boxes -> MobileCount density CSV")
    parser.add_argument("--src", type=Path, required=True, help="YOLO dataset root (DIIF annotated_dataset or Roboflow unzip)")
    parser.add_argument("--dst", type=Path, required=True, help="Output ProcessedData folder")
    parser.add_argument(
        "--sigma-mode",
        choices=("box", "fixed"),
        default="box",
        help="box: sigma from bbox size; fixed: --sigma (ShanghaiTech-B style)",
    )
    parser.add_argument("--sigma", type=float, default=15.0, help="used when --sigma-mode fixed")
    parser.add_argument("--sigma-ratio", type=float, default=0.15, help="sigma = ratio * min(box_w, box_h)")
    parser.add_argument("--sigma-min", type=float, default=2.0)
    parser.add_argument("--sigma-max", type=float, default=40.0)
    args = parser.parse_args()

    src = args.src.expanduser().resolve()
    dst = args.dst.expanduser().resolve()
    if not src.is_dir():
        raise SystemExit(f"src not found: {src}")

    splits = discover_splits(src)
    if not splits:
        raise SystemExit(
            f"no train/val/test folders under {src}. "
            "For DIIF, --src should be the annotated_dataset folder "
            "that contains images/ and labels/."
        )

    reports = {}
    for out_name, img_dir, label_dir in splits:
        reports[out_name] = process_split(
            img_dir,
            label_dir,
            dst / out_name,
            sigma_mode=args.sigma_mode,
            fixed_sigma=args.sigma,
            sigma_ratio=args.sigma_ratio,
            sigma_min=args.sigma_min,
            sigma_max=args.sigma_max,
        )

    manifest = {
        "src": str(src),
        "dst": str(dst),
        "sigma_mode": args.sigma_mode,
        "annotation": "yolo_box_center_as_point",
        "license_reminder": "Keep the upstream CC BY 4.0 attribution; do not git-add images.",
        "splits": reports,
    }
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"wrote {dst / 'manifest.json'}", flush=True)


if __name__ == "__main__":
    main()
