"""Final-package qualification rejects substituted bytes and evaluation labels."""

import json
import tempfile
import unittest
from pathlib import Path

from v21_baked_smoke import check_public_rows, sha, stage_assets


class BakedSmokeTests(unittest.TestCase):
    def fixture(self, root):
        inputs = root / "input"
        assets = inputs / "expanded"
        assets.mkdir(parents=True)
        (assets / "release").mkdir()
        (assets / "release/release.json").write_text('{"frozen": true}\n')
        manifest = {
            "files_sha256": {
                "release/release.json": sha(assets / "release/release.json")
            }
        }
        (assets / "baked-assets.json").write_text(json.dumps(manifest))
        weights = {}
        for kind in ("asr", "llm"):
            path = inputs / (kind + ".safetensors")
            path.write_bytes((kind + " exact final bytes").encode())
            weights[f"release/package/models/{kind}/model.safetensors"] = {
                "filename": path.name,
                "bytes": path.stat().st_size,
                "sha256": sha(path),
            }
        plan = {
            "authorization": "USER-APPROVED v21",
            "mode": "baked-best-cuda20",
            "training": False,
            "promotion": False,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "samples": 20,
            "hard_wall_seconds": 3600,
            "weights": weights,
            "assets_manifest_sha256": sha(assets / "baked-assets.json"),
        }
        return inputs, assets, plan

    def test_expanded_mount_preserves_both_weights_and_refuses_replacement(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            inputs, _, plan = self.fixture(root)
            stage = root / "stage"
            stage_assets(inputs, stage, plan)
            for name, item in plan["weights"].items():
                self.assertEqual(sha(stage / name), item["sha256"])
            with self.assertRaisesRegex(ValueError, "Never replace"):
                stage_assets(inputs, stage, plan)

    def test_substituted_asset_or_weight_fails_before_staging(self):
        for relative in ("expanded/release/release.json", "llm.safetensors"):
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                inputs, _, plan = self.fixture(root)
                path = inputs / relative
                original = path.read_bytes()
                path.write_bytes(b"x" * len(original))
                with self.assertRaises(ValueError):
                    stage_assets(inputs, root / "stage", plan)
                self.assertFalse((root / "stage").exists())

    def test_even_a_pinned_manifest_cannot_escape_the_assets_directory(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            inputs, assets, plan = self.fixture(root)
            external = inputs / "external.txt"
            external.write_text("outside the archive")
            manifest = assets / "baked-assets.json"
            manifest.write_text(
                json.dumps({"files_sha256": {"../external.txt": sha(external)}})
            )
            plan["assets_manifest_sha256"] = sha(manifest)
            with self.assertRaisesRegex(ValueError, "escapes"):
                stage_assets(inputs, root / "stage", plan)
            self.assertFalse((root / "stage").exists())

    def test_duplicate_mount_is_not_arbitrarily_selected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            inputs, assets, plan = self.fixture(root)
            (inputs / "baked-assets.json").write_bytes(
                (assets / "baked-assets.json").read_bytes()
            )
            with self.assertRaisesRegex(ValueError, "one exact expanded"):
                stage_assets(inputs, root / "stage", plan)

    def test_public_selection_rejects_labels_and_transcripts_in_history(self):
        rows = [{"id": f"public_{i:04}", "history": []} for i in range(20)]
        self.assertEqual(len(check_public_rows(rows)), 64)
        for changes in (
            {"label": {}},
            {"final_state": {}},
            {"audio_text": "gold"},
            {"history": [{"role": "user", "text": "gold"}]},
        ):
            with self.subTest(changes=changes):
                changed = [dict(r) for r in rows]
                changed[0].update(changes)
                with self.assertRaisesRegex(ValueError, "supervision"):
                    check_public_rows(changed)
        with self.assertRaisesRegex(ValueError, "twenty distinct"):
            check_public_rows(rows[:-1])
        with self.assertRaisesRegex(ValueError, "twenty distinct"):
            check_public_rows([rows[0]] * 20)


if __name__ == "__main__":
    unittest.main()
