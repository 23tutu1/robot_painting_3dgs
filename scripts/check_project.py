#!/usr/bin/env python3
"""Read-only environment and 3DGS data integrity checks."""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


@dataclass(frozen=True)
class CheckResult:
    level: str
    category: str
    message: str
    path: str | None = None


class Auditor:
    def __init__(self) -> None:
        self.results: list[CheckResult] = []

    def add(
        self, level: str, category: str, message: str, path: Path | None = None
    ) -> None:
        self.results.append(
            CheckResult(level, category, message, str(path) if path else None)
        )

    def check_environment(self) -> None:
        self.add(
            "PASS",
            "environment",
            f"Python {platform.python_version()} on {platform.platform()}",
        )

        nvidia_smi = shutil.which("nvidia-smi")
        if nvidia_smi:
            query = self._run(
                [
                    nvidia_smi,
                    "--query-gpu=name,driver_version,memory.total",
                    "--format=csv,noheader",
                ]
            )
            if query:
                self.add("PASS", "cuda", f"NVIDIA GPU: {query}")
            else:
                self.add("WARN", "cuda", "nvidia-smi exists but returned no GPU data")
        else:
            self.add("WARN", "cuda", "nvidia-smi not found; GPU/driver not verified")

        nvcc = shutil.which("nvcc")
        if nvcc:
            version = self._run([nvcc, "--version"])
            summary = version.splitlines()[-1] if version else "version unavailable"
            self.add("PASS", "cuda", f"CUDA compiler: {summary}")
        else:
            self.add("WARN", "cuda", "nvcc not found; CUDA toolkit not verified")

        if importlib.util.find_spec("torch") is None:
            self.add("INFO", "cuda", "PyTorch is not installed in this environment")
            return

        try:
            import torch

            if torch.cuda.is_available():
                self.add(
                    "PASS",
                    "cuda",
                    f"PyTorch {torch.__version__}, CUDA {torch.version.cuda}, "
                    f"device {torch.cuda.get_device_name(0)}",
                )
            else:
                self.add(
                    "WARN",
                    "cuda",
                    f"PyTorch {torch.__version__} cannot access CUDA",
                )
        except Exception as error:
            self.add("WARN", "cuda", f"PyTorch CUDA query failed: {error}")

    def check_manifests(self, root: Path) -> None:
        if not root.exists():
            self.add("ERROR", "manifest", "Public data directory is missing", root)
            return

        manifests = sorted(
            {
                *root.rglob("dataset_manifest.json"),
                *root.rglob("manifest.json"),
            }
        )
        if not manifests:
            self.add(
                "WARN",
                "manifest",
                "No dataset_manifest.json or manifest.json found",
                root,
            )
            return

        for path in manifests:
            self._check_manifest(path)

    def _check_manifest(self, path: Path) -> None:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            self.add("ERROR", "manifest", f"Cannot parse JSON: {error}", path)
            return

        if not isinstance(data, dict):
            self.add("ERROR", "manifest", "Manifest root must be an object", path)
            return

        required = ("name", "source_url", "license", "data_type")
        missing = [key for key in required if not self._nonempty(data.get(key))]
        if missing:
            self.add(
                "ERROR",
                "manifest",
                f"Missing required fields: {', '.join(missing)}",
                path,
            )
        else:
            self.add("PASS", "manifest", f"Dataset manifest: {data['name']}", path)

        source_url = data.get("source_url")
        if self._nonempty(source_url):
            parsed = urlparse(str(source_url))
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                self.add("ERROR", "manifest", "source_url must be HTTP(S)", path)

        data_type = data.get("data_type")
        allowed_types = {"multiview", "rgbd", "pretrained_3dgs"}
        if self._nonempty(data_type) and data_type not in allowed_types:
            self.add(
                "ERROR",
                "manifest",
                f"data_type must be one of: {', '.join(sorted(allowed_types))}",
                path,
            )

        checksum = data.get("checksum")
        if checksum is None:
            self.add("WARN", "manifest", "checksum is not recorded", path)
        elif not isinstance(checksum, dict) or not all(
            self._nonempty(checksum.get(key)) for key in ("algorithm", "value")
        ):
            self.add(
                "ERROR",
                "manifest",
                "checksum requires non-empty algorithm and value",
                path,
            )

        for key in ("images_path", "colmap_path", "checkpoint_path"):
            value = data.get(key)
            if not self._nonempty(value):
                continue
            referenced = Path(str(value))
            if not referenced.is_absolute():
                referenced = path.parent / referenced
            if not referenced.exists():
                self.add(
                    "ERROR",
                    "manifest",
                    f"{key} does not exist: {value}",
                    path,
                )

    def check_colmap(self, root: Path) -> None:
        if not root.exists():
            self.add("ERROR", "colmap", "COLMAP directory is missing", root)
            return

        model_dirs = self._find_colmap_models(root)
        if not model_dirs:
            self.add(
                "WARN",
                "colmap",
                "No complete sparse model found; expected cameras/images/points3D",
                root,
            )
            return

        for model_dir, model_format in model_dirs:
            self.add(
                "PASS",
                "colmap",
                f"Complete COLMAP {model_format} sparse model",
                model_dir,
            )
            images_dir = self._find_images_dir(root, model_dir)
            if images_dir is None:
                self.add(
                    "WARN",
                    "colmap",
                    "Sparse model found but no sibling images/input directory",
                    model_dir,
                )
            else:
                image_count = sum(
                    1
                    for item in images_dir.iterdir()
                    if item.is_file()
                    and item.suffix.lower()
                    in {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
                )
                level = "PASS" if image_count >= 2 else "WARN"
                self.add(
                    level,
                    "colmap",
                    f"Image directory contains {image_count} image(s)",
                    images_dir,
                )

    def check_checkpoints(self, root: Path) -> None:
        if not root.exists():
            self.add(
                "ERROR", "checkpoint", "Pretrained checkpoint directory is missing", root
            )
            return

        point_clouds = sorted(root.rglob("point_cloud.ply"))
        if not point_clouds:
            self.add(
                "WARN",
                "checkpoint",
                "No official 3DGS point_cloud/iteration_*/point_cloud.ply found",
                root,
            )
            return

        valid_count = 0
        for point_cloud in point_clouds:
            iteration_dir = point_cloud.parent
            if (
                iteration_dir.name.startswith("iteration_")
                and iteration_dir.parent.name == "point_cloud"
            ):
                valid_count += 1
                if point_cloud.stat().st_size == 0:
                    self.add(
                        "ERROR", "checkpoint", "point_cloud.ply is empty", point_cloud
                    )
                else:
                    self.add(
                        "PASS",
                        "checkpoint",
                        f"3DGS point cloud ({point_cloud.stat().st_size} bytes)",
                        point_cloud,
                    )

                model_root = iteration_dir.parent.parent
                if not (model_root / "cameras.json").is_file():
                    self.add(
                        "WARN",
                        "checkpoint",
                        "cameras.json is missing from model root",
                        model_root,
                    )
                if not (model_root / "cfg_args").is_file():
                    self.add(
                        "INFO",
                        "checkpoint",
                        "cfg_args is missing; source dataset may need manual association",
                        model_root,
                    )

        if valid_count == 0:
            self.add(
                "WARN",
                "checkpoint",
                "PLY files exist, but none use the official iteration layout",
                root,
            )

    @staticmethod
    def _run(command: list[str]) -> str:
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                check=False,
                text=True,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError):
            return ""
        output = completed.stdout.strip() or completed.stderr.strip()
        return " | ".join(line.strip() for line in output.splitlines() if line.strip())

    @staticmethod
    def _nonempty(value: Any) -> bool:
        return isinstance(value, str) and bool(value.strip())

    @staticmethod
    def _find_colmap_models(root: Path) -> list[tuple[Path, str]]:
        candidates = [root, *sorted(path for path in root.rglob("*") if path.is_dir())]
        models: list[tuple[Path, str]] = []
        for candidate in candidates:
            binary = all(
                (candidate / name).is_file()
                for name in ("cameras.bin", "images.bin", "points3D.bin")
            )
            text = all(
                (candidate / name).is_file()
                for name in ("cameras.txt", "images.txt", "points3D.txt")
            )
            if binary:
                models.append((candidate, "binary"))
            elif text:
                models.append((candidate, "text"))
        return models

    @staticmethod
    def _find_images_dir(root: Path, model_dir: Path) -> Path | None:
        search_roots = [root, model_dir.parent, model_dir.parent.parent]
        for search_root in search_roots:
            for name in ("images", "input", "raw_images"):
                candidate = search_root / name
                if candidate.is_dir():
                    return candidate
        return None


def parse_args() -> argparse.Namespace:
    project_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Read-only CUDA, manifest, COLMAP, and 3DGS checkpoint audit."
    )
    parser.add_argument("--project-root", type=Path, default=project_root)
    parser.add_argument("--public-data", type=Path)
    parser.add_argument("--colmap", type=Path)
    parser.add_argument("--pretrained", type=Path)
    parser.add_argument("--json", action="store_true", dest="json_output")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Return non-zero when warnings are present as well as errors.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    project_root = args.project_root.resolve()
    public_data = (args.public_data or project_root / "data" / "public").resolve()
    colmap = (args.colmap or project_root / "data" / "my_capture" / "colmap").resolve()
    pretrained = (args.pretrained or project_root / "data" / "pretrained").resolve()

    auditor = Auditor()
    auditor.check_environment()
    auditor.check_manifests(public_data)
    auditor.check_colmap(colmap)
    auditor.check_checkpoints(pretrained)

    counts = {
        level: sum(result.level == level for result in auditor.results)
        for level in ("PASS", "INFO", "WARN", "ERROR")
    }
    if args.json_output:
        print(
            json.dumps(
                {
                    "project_root": str(project_root),
                    "summary": counts,
                    "results": [asdict(result) for result in auditor.results],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for result in auditor.results:
            location = f" [{result.path}]" if result.path else ""
            print(f"{result.level:5} {result.category:11} {result.message}{location}")
        print(
            "\nSummary: "
            + ", ".join(f"{level}={count}" for level, count in counts.items())
        )

    if counts["ERROR"] or (args.strict and counts["WARN"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
