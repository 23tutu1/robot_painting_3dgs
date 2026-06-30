#!/usr/bin/env python3
"""Check or install the DN-Splatter package on a Linux GPU machine."""

from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DN_SPLATTER_ROOT = PROJECT_ROOT / "external" / "dn-splatter"


def run(command: list[str]) -> None:
    print("+", " ".join(command))
    subprocess.run(command, cwd=PROJECT_ROOT, check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--install",
        action="store_true",
        help="Install DN-Splatter into the active Linux virtual environment.",
    )
    args = parser.parse_args()

    errors: list[str] = []
    if platform.system() != "Linux":
        errors.append("DN-Splatter setup is supported here only on Linux.")
    if shutil.which("nvidia-smi") is None:
        errors.append("nvidia-smi is missing.")
    if not (DN_SPLATTER_ROOT / "pyproject.toml").is_file():
        errors.append(
            "external/dn-splatter is missing; clone the official repository first."
        )

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    run(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"])
    if not args.install:
        print("Environment check passed. Re-run with --install to install dependencies.")
        return 0

    run([sys.executable, "-m", "pip", "install", "--upgrade", "pip"])
    run([sys.executable, "-m", "pip", "install", "-e", str(DN_SPLATTER_ROOT)])
    run([sys.executable, "-c", "import torch; assert torch.cuda.is_available()"])
    run([sys.executable, "-c", "import dn_splatter, nerfstudio, gsplat"])
    print("DN-Splatter installation verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
