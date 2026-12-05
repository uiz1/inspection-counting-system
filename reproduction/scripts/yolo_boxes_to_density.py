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

DIIF photos are 1536–4032 px. --max-side 1024 (default) keeps density CSVs
trainable and avoids multi-GB outputs. Use --max-side 0 to keep native size.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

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


def fit_max_side(width: int, height: int, max_side: int) -> tuple[int, int]:
    """Scale so the long side <= max_side, then snap both axes to multiples of 16."""
    if max_side > 0 and max(width, height) > max_side:
        scale = max_side / float(max(width, height))
        width = max(1, int(round(width * scale)))
        height = max(1, int(round(height * scale)))
    dst_w = max(16, width // 16 * 16)
    dst_h = max(16, height // 16 * 16)
    return dst_w, dst_h


def splat_gaussian(den: np.ndarray, x: float, y: float, sigma: float) -> None:
    """Add a normalized 2D Gaussian around (x, y). Integral is ~1 if not clipped."""
    if sigma <= 0:
        return
    h, w = den.shape
    radius = int(math.ceil(3.0 * sigma))
    x0 = max(0, int(math.floor(x - radius)))
    x1 = min(w, int(math.ceil(x + radius)) + 1)
    y0 = max(0, int(math.floor(y - radius)))
    y1 = min(h, int(math.ceil(y + radius)) + 1)
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    g = np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2.0 * sigma * sigma))
    g /= 2.0 * math.pi * sigma * sigma
    den[y0:y1, x0:x1] += g.astype(np.float32, copy=False)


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
            splat_gaussian(den, x, y, sigma)
        meta.append({"x": float(x), "y": float(y), "box_w": float(bw), "box_h": float(bh), "sigma": float(sigma)})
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
    max_side: int,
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
        dst_wd, dst_ht = fit_max_side(wd, ht, max_side)
        if (dst_wd, dst_ht) != (wd, ht):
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
        pd.DataFrame(den).to_csv(
            out_den / f"{stem}.csv",
            header=False,
            index=False,
            float_format="%.6g",
        )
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
    parser.add_argument(
        "--max-side",
        type=int,
        default=1024,
        help="resize so max(H,W) <= this, then snap to multiples of 16; 0 keeps native size",
    )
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
            max_side=args.max_side,
        )

    manifest = {
        "src": str(src),
        "dst": str(dst),
        "sigma_mode": args.sigma_mode,
        "max_side": args.max_side,
        "annotation": "yolo_box_center_as_point",
        "source": "DIIF Log-End Image Dataset, Zenodo 10.5281/zenodo.22894169, CC BY 4.0",
        "license_reminder": "Keep the upstream CC BY 4.0 attribution; do not git-add images.",
        "splits": reports,
    }
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"wrote {dst / 'manifest.json'}", flush=True)


if __name__ == "__main__":
    main()
