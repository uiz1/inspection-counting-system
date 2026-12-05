#!/usr/bin/env python3
"""Evaluate a MobileCount .pth on a ProcessedData split (train/val/test).

Example:

  python eval_split.py \\
    --data ../ProcessedData/wood_log_counting/test \\
    --model exp/wood.pth \\
    --mean 0.5148442108362957,0.5241640432233041,0.5380424271507886 \\
    --std 0.1556352150902271,0.1510686117473334,0.21512910370915372
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torchvision.transforms as standard_transforms
from PIL import Image

from models.CC import CrowdCounter


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True, help="split folder with img/ and den/")
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--net", default="MobileCount")
    parser.add_argument("--gpu", type=int, default=0)
    parser.add_argument("--log-para", type=float, default=2550.0)
    parser.add_argument("--mean", default="0.452016860247,0.447249650955,0.431981861591")
    parser.add_argument("--std", default="0.23242045939,0.224925786257,0.221840232611")
    args = parser.parse_args()

    mean = [float(x) for x in args.mean.split(",")]
    std = [float(x) for x in args.std.split(",")]
    transform = standard_transforms.Compose(
        [standard_transforms.ToTensor(), standard_transforms.Normalize(mean, std)]
    )

    net = CrowdCounter([args.gpu], args.net)
    state = torch.load(str(args.model), map_location=f"cuda:{args.gpu}")
    net.load_state_dict(state)
    net.cuda()
    net.eval()

    img_dir = args.data / "img"
    den_dir = args.data / "den"
    files = sorted(p for p in img_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    if not files:
        raise SystemExit(f"no images in {img_dir}")

    abs_err = []
    sq_err = []
    with torch.no_grad():
        for path in files:
            img = Image.open(path).convert("RGB")
            den = pd.read_csv(den_dir / f"{path.stem}.csv", header=None).values.astype(np.float32)
            gt = float(den.sum())
            tensor = transform(img).unsqueeze(0).cuda()
            pred = net.test_forward(tensor)
            pred_count = float(pred.sum()) / args.log_para
            abs_err.append(abs(pred_count - gt))
            sq_err.append((pred_count - gt) ** 2)
            print(f"{path.name}: pred={pred_count:.2f} gt={gt:.2f} ae={abs_err[-1]:.2f}", flush=True)

    mae = float(np.mean(abs_err))
    mse = float(np.sqrt(np.mean(sq_err)))
    print(f"n={len(files)} MAE={mae:.4f} MSE={mse:.4f}")


if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    main()
