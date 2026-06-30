#!/usr/bin/env python3
"""Render DN-Splatter outputs and create the canonical channel files."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DN_RENDER_SCRIPT = (
    PROJECT_ROOT
    / "external"
    / "dn-splatter"
    / "dn_splatter"
    / "scripts"
    / "render_model.py"
)
RAW_OUTPUT = PROJECT_ROOT / "outputs" / "dn_render_raw"
CHANNEL_OUTPUT = PROJECT_ROOT / "outputs" / "gs_render"


def first_file(root: Path, pattern: str) -> Path | None:
    return next(iter(sorted(root.glob(pattern))), None)


def mark_missing(channel: str, reason: str) -> None:
    marker = CHANNEL_OUTPUT / f"{channel}.MISSING"
    marker.write_text(reason + "\n", encoding="utf-8")
    print(f"MISSING {channel}: {reason}")


def canonicalize(split: str, view: str | None) -> int:
    try:
        import cv2
        import numpy as np
    except ImportError:
        print("ERROR: OpenCV and NumPy are required.", file=sys.stderr)
        return 1

    source = RAW_OUTPUT / split / "pred"
    CHANNEL_OUTPUT.mkdir(parents=True, exist_ok=True)

    rgb = source / "rgb" / f"{view}.png" if view else first_file(source, "rgb/*.png")
    depth_vis = (
        source / "depth" / "colorised" / f"{view}.png"
        if view
        else first_file(source, "depth/colorised/*.png")
    )
    depth_raw = (
        source / "depth" / "raw" / f"{view}.npy"
        if view
        else first_file(source, "depth/raw/*.npy")
    )
    normal = (
        source / "normal" / f"{view}.png"
        if view
        else first_file(source, "normal/*.png")
    )

    if rgb and rgb.is_file():
        shutil.copy2(rgb, CHANNEL_OUTPUT / "rgb.png")
    else:
        mark_missing("rgb", "DN-Splatter did not render RGB for the selected view.")

    if depth_vis and depth_vis.is_file():
        shutil.copy2(depth_vis, CHANNEL_OUTPUT / "depth.png")
    else:
        mark_missing("depth", "DN-Splatter did not render depth for the selected view.")

    if depth_raw and depth_raw.is_file():
        shutil.copy2(depth_raw, CHANNEL_OUTPUT / "depth.npy")
        depth = np.load(depth_raw, allow_pickle=False).squeeze()
        mask = (np.isfinite(depth) & (depth > 0)).astype(np.uint8) * 255
        cv2.imwrite(str(CHANNEL_OUTPUT / "mask.png"), mask)
    else:
        mark_missing("mask", "A valid rendered depth array is required for the mask.")

    if normal and normal.is_file():
        shutil.copy2(normal, CHANNEL_OUTPUT / "normal.png")
    else:
        mark_missing(
            "normal",
            "The loaded DN-Splatter checkpoint has no predicted normal output.",
        )

    required = ("rgb.png", "depth.png", "normal.png", "mask.png")
    missing = [name for name in required if not (CHANNEL_OUTPUT / name).is_file()]
    if missing:
        print("Incomplete channels:", ", ".join(missing), file=sys.stderr)
        return 2
    print(f"Canonical channels written to {CHANNEL_OUTPUT.relative_to(PROJECT_ROOT)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--split", choices=("train", "eval"), default="eval")
    parser.add_argument("--view", help="Image stem; defaults to the first rendered view.")
    parser.add_argument(
        "--reuse-render",
        action="store_true",
        help="Skip DN-Splatter rendering and canonicalize existing raw outputs.",
    )
    args = parser.parse_args()

    config = args.config.expanduser().resolve()
    if not args.reuse_render:
        if not DN_RENDER_SCRIPT.is_file():
            print("ERROR: external/dn-splatter is missing.", file=sys.stderr)
            return 1
        if not config.is_file():
            print(f"ERROR: config not found: {config}", file=sys.stderr)
            return 1
        command = [
            sys.executable,
            str(DN_RENDER_SCRIPT),
            "--load-config",
            str(config),
            "--output-dir",
            RAW_OUTPUT.relative_to(PROJECT_ROOT).as_posix(),
            "--split",
            args.split,
        ]
        print("+", " ".join(command))
        subprocess.run(command, cwd=PROJECT_ROOT, check=True)

    return canonicalize(args.split, args.view)


if __name__ == "__main__":
    raise SystemExit(main())
