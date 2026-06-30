import json
import tempfile
import unittest
from pathlib import Path

from scripts.check_project import Auditor


class AuditorTests(unittest.TestCase):
    def test_valid_manifest_and_referenced_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "images").mkdir()
            manifest = {
                "name": "public-scene",
                "source_url": "https://example.org/scene",
                "license": "research",
                "data_type": "multiview",
                "checksum": {"algorithm": "sha256", "value": "abc123"},
                "images_path": "images",
            }
            (root / "dataset_manifest.json").write_text(
                json.dumps(manifest), encoding="utf-8"
            )

            auditor = Auditor()
            auditor.check_manifests(root)

            self.assertFalse(
                any(result.level == "ERROR" for result in auditor.results)
            )
            self.assertTrue(
                any(result.level == "PASS" for result in auditor.results)
            )

    def test_manifest_rejects_missing_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "manifest.json").write_text(
                json.dumps({"name": "incomplete"}), encoding="utf-8"
            )

            auditor = Auditor()
            auditor.check_manifests(root)

            self.assertTrue(
                any(
                    result.level == "ERROR"
                    and "Missing required fields" in result.message
                    for result in auditor.results
                )
            )

    def test_colmap_binary_model_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            model = root / "sparse" / "0"
            model.mkdir(parents=True)
            for name in ("cameras.bin", "images.bin", "points3D.bin"):
                (model / name).write_bytes(b"placeholder")
            images = root / "images"
            images.mkdir()
            (images / "000001.jpg").write_bytes(b"x")
            (images / "000002.jpg").write_bytes(b"x")

            auditor = Auditor()
            auditor.check_colmap(root)

            self.assertTrue(
                any(
                    result.level == "PASS"
                    and "binary sparse model" in result.message
                    for result in auditor.results
                )
            )

    def test_official_checkpoint_layout_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            model = root / "scene"
            iteration = model / "point_cloud" / "iteration_30000"
            iteration.mkdir(parents=True)
            (iteration / "point_cloud.ply").write_bytes(b"ply\n")
            (model / "cameras.json").write_text("[]", encoding="utf-8")

            auditor = Auditor()
            auditor.check_checkpoints(root)

            self.assertTrue(
                any(
                    result.level == "PASS"
                    and "3DGS point cloud" in result.message
                    for result in auditor.results
                )
            )


if __name__ == "__main__":
    unittest.main()
