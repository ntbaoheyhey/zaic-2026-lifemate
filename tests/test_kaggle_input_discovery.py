import json
import os
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class KaggleInputTests(unittest.TestCase):
    def run_audio_cell(self, root, compressed=False, count=1):
        work = root / "working"
        work.mkdir()
        for i in range(count):
            mount = root / "input/datasets/synthetic-owner" / f"dataset-{i}"
            mount.mkdir(parents=True)
            payload = (root / f"source-{i}" if compressed else mount) / "payload"
            for relative in (
                "package/package.json",
                "dev-a-input/bundle.json",
                "setup/materialize_cuda_package.py",
            ):
                path = payload / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("{}")
            if compressed:
                with tarfile.open(mount / "bundle.tar.gz", "w:gz") as archive:
                    archive.add(payload, arcname="payload")
        nb = json.loads(
            Path("kaggle/jobs/k1-e5-audio-backends-v5-03/notebook.ipynb").read_text()
        )
        scope = {}
        with patch.object(Path, "cwd", return_value=work), patch.dict(os.environ):
            exec(  # noqa: S102 — test the repository-owned setup before model imports.
                compile("".join(nb["cells"][0]["source"]), "audio-setup", "exec"),
                scope,
            )
        return scope

    def test_audio_payload_accepts_kaggle_extraction_and_retained_archive(self):
        for compressed in (False, True):
            with (
                self.subTest(compressed=compressed),
                tempfile.TemporaryDirectory() as tmp,
            ):
                scope = self.run_audio_cell(Path(tmp), compressed)
                self.assertTrue((scope["PACKAGE"] / "package.json").is_file())
                self.assertTrue((scope["DATA"] / "bundle.json").is_file())

    def test_ambiguous_extracted_audio_payloads_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(AssertionError):
            self.run_audio_cell(Path(tmp), count=2)

    def run_setup_cell(self, root, count=1):
        work = root / "working"
        work.mkdir()
        for i in range(count):
            data = root / "input/datasets/synthetic-owner" / f"dataset-{i}"
            data.mkdir(parents=True)
            (data / "manifest.json").write_text("{}")
            (data / "config.json").write_text('{"synthetic":true}')
        nb = json.loads(
            Path("kaggle/jobs/k3-e5-lr1e4-v5-02/notebook.ipynb").read_text()
        )
        scope = {}
        with patch.object(Path, "cwd", return_value=work), patch.dict(os.environ):
            exec(  # noqa: S102 — execute the repository-owned setup cell before GPU imports.
                compile("".join(nb["cells"][1]["source"]), "notebook-setup", "exec"),
                scope,
            )
        return scope

    def test_nested_dataset_mount_is_discovered_before_model_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            scope = self.run_setup_cell(Path(tmp))
            self.assertTrue((scope["BUNDLE"] / "manifest.json").exists())
            self.assertEqual(scope["config"], {"synthetic": True})
            self.assertFalse(scope["MODEL"].exists())

    def test_ambiguous_inputs_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(AssertionError):
            self.run_setup_cell(Path(tmp), count=2)

    def test_active_titles_follow_requested_prefix_and_length(self):
        for job in (
            "k3-e5-lr1e4-v5-02",
            "k3-e5-lr5e5-v5-02",
            "k1-e5-audio-backends-v5-02",
            "k3-e5-lr1e4-v5-03",
            "k3-e5-lr5e5-v5-03",
            "k1-e5-audio-backends-v5-03",
        ):
            for file, prefix in (
                ("kernel-metadata.json", "[Notebook]ZAIC26_"),
                ("dataset-metadata.json", "[Dataset]ZAIC26_"),
            ):
                meta = json.loads((Path("kaggle/jobs") / job / file).read_text())
                self.assertTrue(meta["title"].startswith(prefix))
                self.assertLessEqual(len(meta["title"]), 50)
