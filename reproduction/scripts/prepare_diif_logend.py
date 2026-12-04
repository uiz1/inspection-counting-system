#!/usr/bin/env python3
"""Download the DIIF log-end YOLO zip (Zenodo) and convert to ProcessedData.

If --src already points at annotated_dataset (images/ + labels/), skip download.

Example:

  python scripts/prepare_diif_logend.py \\
    --src E:\\bishe_light_data\\wood\\annotated_dataset \\
    --dst E:\\bishe_light_data\\wood\\ProcessedData\\wood_log_counting
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import zipfile
from pathlib import Path
from urllib.request import urlretrieve

ZENODO_ZIP_URL = (
    "https://zenodo.org/api/records/22894169/files/"
    "DIIF_logend_annotated_dataset.zip/content"
)
EXPECTED_MD5 = "d4cc4bba8f5c61d07677bd6b34c6999d"


def md5sum(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def looks_like_dataset(src: Path) -> bool:
    return (src / "images").is_dir() and (src / "labels").is_dir()


def download_and_extract(raw_dir: Path) -> Path:
    raw_dir.mkdir(parents=True, exist_ok=True)
    zip_path = raw_dir / "DIIF_logend_annotated_dataset.zip"
    if not zip_path.is_file() or md5sum(zip_path) != EXPECTED_MD5:
        print(f"downloading {ZENODO_ZIP_URL}", flush=True)
        urlretrieve(ZENODO_ZIP_URL, zip_path)
        digest = md5sum(zip_path)
        if digest != EXPECTED_MD5:
            raise SystemExit(f"md5 mismatch: got {digest}, expected {EXPECTED_MD5}")
    extract_dir = raw_dir / "extracted"
    annotated = extract_dir / "annotated_dataset"
    if not looks_like_dataset(annotated):
        print(f"extracting {zip_path}", flush=True)
        extract_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(extract_dir)
    if not looks_like_dataset(annotated):
        raise SystemExit(f"annotated_dataset not found under {extract_dir}")
    return annotated


def main() -> None:
    parser = argparse.ArgumentParser(description="Download DIIF + convert YOLO boxes to density CSV")
    parser.add_argument(
        "--src",
        type=Path,
        default=None,
        help="existing annotated_dataset folder; omit to download from Zenodo",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("datasets_raw") / "diif",
        help="where to store the Zenodo zip when --src is omitted",
    )
    parser.add_argument(
        "--dst",
        type=Path,
        default=Path("ProcessedData") / "wood_log_counting",
        help="output ProcessedData folder",
    )
    parser.add_argument("--max-side", type=int, default=1024)
    args = parser.parse_args()

    src = args.src.expanduser().resolve() if args.src else download_and_extract(args.raw_dir.expanduser().resolve())
    if not looks_like_dataset(src):
        raise SystemExit(f"need images/ and labels/ under {src}")

    converter = Path(__file__).with_name("yolo_boxes_to_density.py")
    cmd = [
        sys.executable,
        str(converter),
        "--src",
        str(src),
        "--dst",
        str(args.dst.expanduser().resolve()),
        "--max-side",
        str(args.max_side),
    ]
    print(" ".join(cmd), flush=True)
    raise SystemExit(subprocess.call(cmd))


if __name__ == "__main__":
    main()
