#!/usr/bin/env python3
"""Generate C3-style ProcessedData (img + density CSV) from raw ShanghaiTech.

SHHA: fixed Gaussian sigma=4 (repo datasets/SHHA/readme.md: processed data uses
fixed kernel). SHHB: sigma=15 (C3 Framework convention).
Resize H/W to multiples of 16. Density saved as CSV because Dataset reads CSV.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from scipy.io import loadmat
from scipy.ndimage import gaussian_filter

RAW = Path(os.environ.get("SHANGHAITECH_RAW", "/agent/repos/datasets_raw"))
DST = Path(os.environ.get("PROCESSED_DATA", "/agent/repos/ProcessedData"))

SPECS = {
    "shanghaitech_part_A": {
        "src": RAW / "part_A_final",
        "sigma": 4.0,
    },
    "shanghaitech_part_B": {
        "src": RAW / "part_B_final",
        "sigma": 15.0,
    },
}


def points_from_mat(mat_path: Path) -> np.ndarray:
    mat = loadmat(str(mat_path))
    pts = mat["image_info"][0, 0][0, 0][0]
    return np.asarray(pts, dtype=np.float64)


def density_from_points(pts: np.ndarray, h: int, w: int, sigma: float) -> np.ndarray:
    den = np.zeros((h, w), dtype=np.float32)
    if pts is None or len(pts) == 0:
        return den
    for x, y in pts:
        ix, iy = int(round(x)), int(round(y))
        if 0 <= ix < w and 0 <= iy < h:
            den[iy, ix] += 1.0
    return gaussian_filter(den, sigma=sigma, mode="constant")


def process_split(src_split: Path, dst_split: Path, sigma: float) -> int:
    img_dir = src_split / "images"
    gt_dir = src_split / "ground_truth"
    out_img = dst_split / "img"
    out_den = dst_split / "den"
    out_img.mkdir(parents=True, exist_ok=True)
    out_den.mkdir(parents=True, exist_ok=True)

    n = 0
    for img_path in sorted(img_dir.glob("IMG_*.jpg")):
        mat_path = gt_dir / img_path.name.replace("IMG_", "GT_IMG_").replace(".jpg", ".mat")
        if not mat_path.exists():
            raise FileNotFoundError(mat_path)

        img = Image.open(img_path)
        if img.mode != "RGB":
            img = img.convert("RGB")
        wd, ht = img.size
        dst_wd, dst_ht = wd // 16 * 16, ht // 16 * 16
        rate_w = dst_wd / float(wd)
        rate_h = dst_ht / float(ht)
        img = img.resize((dst_wd, dst_ht), Image.BILINEAR)

        pts = points_from_mat(mat_path)
        if pts.size:
            pts = pts.copy()
            pts[:, 0] *= rate_w
            pts[:, 1] *= rate_h

        den = density_from_points(pts, dst_ht, dst_wd, sigma)
        img.save(out_img / img_path.name)
        pd.DataFrame(den).to_csv(out_den / (img_path.stem + ".csv"), header=False, index=False)
        n += 1
        if n % 20 == 0:
            print(f"  {dst_split}: {n} done", flush=True)
    return n


def main() -> None:
    for name, spec in SPECS.items():
        src = spec["src"]
        sigma = spec["sigma"]
        dst = DST / name
        print(f"== {name} sigma={sigma} from {src}", flush=True)
        n_train = process_split(src / "train_data", dst / "train", sigma)
        n_test = process_split(src / "test_data", dst / "test", sigma)
        print(f"== {name} train={n_train} test={n_test}", flush=True)


if __name__ == "__main__":
    main()
