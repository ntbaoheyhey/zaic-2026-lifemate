import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from kaggle_inputs import restore_external_weights, sha256_file
from kaggle_preflight import preflight


class ExternalWeightTests(unittest.TestCase):
    def fixture(self, root):
        bundle, inputs = root / "bundle", root / "input"
        bundle.mkdir()
        source = inputs / "kernels/owner/run/asr-result/merged-asr/model.safetensors"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"synthetic opaque weight bytes; never load a model")
        relative = "package/models/asr/model.safetensors"
        spec = {
            relative: {
                "source_suffix": "asr-result/merged-asr/model.safetensors",
                "sha256": sha256_file(source),
            }
        }
        (bundle / "kaggle-manifest.json").write_text(
            json.dumps({"files_sha256": {relative: sha256_file(source)}})
        )
        return bundle, inputs, source, relative, spec

    def test_restore_exact_bytes_including_cross_device_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle, inputs, source, relative, spec = self.fixture(Path(tmp))
            before = (bundle / "kaggle-manifest.json").read_bytes()
            with patch("kaggle_inputs.os.link", side_effect=OSError("cross device")):
                restore_external_weights(bundle, inputs, spec)
            self.assertEqual((bundle / relative).read_bytes(), source.read_bytes())
            self.assertEqual((bundle / "kaggle-manifest.json").read_bytes(), before)
            with self.assertRaisesRegex(ValueError, "declaration"):
                restore_external_weights(bundle, inputs, spec)

    def test_wrong_source_hash_is_rejected_before_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle, inputs, source, relative, spec = self.fixture(Path(tmp))
            source.write_bytes(b"wrong checkpoint")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                restore_external_weights(bundle, inputs, spec)
            self.assertFalse((bundle / relative).exists())

    def test_missing_or_ambiguous_source_is_rejected(self):
        for missing in (True, False):
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as tmp:
                bundle, inputs, source, relative, spec = self.fixture(Path(tmp))
                if missing:
                    source.unlink()
                else:
                    other = inputs / "second/asr-result/merged-asr/model.safetensors"
                    other.parent.mkdir(parents=True)
                    other.write_bytes(source.read_bytes())
                with self.assertRaisesRegex(ValueError, "exactly one"):
                    restore_external_weights(bundle, inputs, spec)
                self.assertFalse((bundle / relative).exists())

    def test_declaration_cannot_change_manifest_or_escape_paths(self):
        for field, value in (
            ("sha256", "0" * 64),
            ("source_suffix", "../model.safetensors"),
            ("target", "../escape/model.safetensors"),
        ):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                bundle, inputs, _, relative, spec = self.fixture(Path(tmp))
                if field == "target":
                    spec[value] = spec.pop(relative)
                else:
                    spec[relative][field] = value
                with self.assertRaisesRegex(ValueError, "declaration"):
                    restore_external_weights(bundle, inputs, spec)

    def test_external_mount_is_present_in_all_four_preflight_layouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dataset, external = root / "dataset", root / "external"
            dataset.mkdir()
            external.mkdir()
            (dataset / "marker.txt").write_text("primary")
            (external / "model.safetensors").write_bytes(b"synthetic")
            source = (
                "from pathlib import Path\n"
                "files=list((Path.cwd().parent/'input/kernels').rglob('model.safetensors'))\n"
                "assert len(files)==1 and files[0].read_bytes()==b'synthetic'\n"
                "prepared={'config': {'checked': True}}\n"
            )
            notebook = root / "notebook.ipynb"
            notebook.write_text(
                json.dumps(
                    {
                        "metadata": {
                            "kernelspec": {"name": "python3", "language": "python"}
                        },
                        "cells": [
                            {
                                "cell_type": "code",
                                "metadata": {"tags": ["lifemate-preflight"]},
                                "source": source.splitlines(keepends=True),
                            }
                        ],
                    }
                )
            )
            result = preflight(notebook, dataset, [external])
            self.assertEqual(len(result["layouts"]), 4)
            self.assertTrue(all(row["passed"] for row in result["layouts"]))
