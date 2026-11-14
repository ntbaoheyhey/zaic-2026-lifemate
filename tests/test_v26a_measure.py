"""Measurement isolation and payload-integrity checks, with invented inputs."""

import base64
import copy
import json
import tempfile
import unittest
import zlib
from pathlib import Path

from v26a_a152_worker import validate
from v26a_measure import (
    FLAGS,
    OVERLAYS,
    digest,
    evaluation_asset,
    evaluation_directory,
    revised_public,
)


def encoded(value):
    raw = json.dumps(value).encode()
    return base64.b64encode(raw).decode(), digest(raw)


class MeasurementTests(unittest.TestCase):
    def test_local_bundle_reads_only_pinned_visible_evaluation_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            contents = {
                "manifest.json": {"files_sha256": {}},
                "audio.jsonl": {
                    "id": "train_fixture",
                    "audio": "fixture.wav",
                    "context": {},
                    "history": [],
                },
                "gold.jsonl": {
                    "id": "train_fixture",
                    "audio_text": "fixture",
                    "context": {},
                    "history": [],
                },
            }
            pins = {}
            for name, row in contents.items():
                raw = (json.dumps(row) + "\n").encode()
                (root / name).write_bytes(raw)
                pins["g1-evaluation/" + name] = digest(raw)
            pins["scoring/gold.jsonl"] = "never-open-this"
            plan = {
                "pins": pins,
                "config": {
                    "evaluation_spec": {
                        "evaluation_manifest_sha256": pins[
                            "g1-evaluation/manifest.json"
                        ]
                    }
                },
            }
            selected = evaluation_directory(plan, root)
            self.assertEqual(
                set(selected), {"g1-evaluation/" + name for name in contents}
            )
            raw = (json.dumps({**contents["audio.jsonl"], "label": {}}) + "\n").encode()
            (root / "audio.jsonl").write_bytes(raw)
            pins["g1-evaluation/audio.jsonl"] = digest(raw)
            with self.assertRaisesRegex(ValueError, "labels"):
                evaluation_directory(plan, root)

    def fixture(self, root):
        for name in OVERLAYS:
            p = root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("# Synthetic source fixture\n")
        values = {
            "spec.json": {
                "alpha": 1,
                "controller": {"block_repeated_calls": True},
                "asr_sha256": {},
                "adapter_sha256": {"weight": "fixed"},
            },
            "reference.json": {
                "measurement_policy": "v22-public-measurement",
                "source_sha256": {"scripts/v208_public.py": digest(b"{}")},
            },
            "scripts/v208_public.py": {},
        }
        pairs = {n: encoded(v) for n, v in values.items()}
        plan = {
            "job": "fixture",
            "authorization": "USER-APPROVED v22-A",
            "training": False,
            "promotion": False,
            "mode": "public-audio",
            "index": 0,
            "samples": 317,
            "hard_wall_seconds": 14400,
            "files": {n: v[0] for n, v in pairs.items()},
            "pins": {n: v[1] for n, v in pairs.items()},
            "model": {},
            "packages": {},
            "input_manifest_sha256": "first",
            "input_archive_sha256": "first-archive",
        }
        plan["paired_shard"] = {
            **copy.deepcopy(plan),
            "index": 1,
            "input_manifest_sha256": "second",
            "input_archive_sha256": "second-archive",
        }
        return plan

    def test_off_retains_parent_settings_and_all_arms_retain_weights_and_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = self.fixture(root)
            previous = copy.deepcopy(original)
            spec = json.loads(base64.b64decode(original["files"]["spec.json"]))
            for variant, expected in (
                ("off", (False, False, False)),
                ("date", (False, True, False)),
                ("recovery", (True, False, False)),
                ("all", (True, True, True)),
            ):
                result = revised_public(original, root, variant, "v26a-fixture")
                actual = json.loads(base64.b64decode(result["files"]["spec.json"]))
                self.assertEqual(result["v26_flags"], dict(zip(FLAGS, expected)))
                self.assertEqual(actual["adapter_sha256"], spec["adapter_sha256"])
                self.assertEqual(actual["asr_sha256"], spec["asr_sha256"])
                self.assertEqual(result["input_archive_sha256"], "first-archive")
                self.assertEqual(
                    result["paired_shard"]["input_archive_sha256"], "second-archive"
                )
                self.assertEqual(result["files"], result["paired_shard"]["files"])
                self.assertEqual(result["pins"], result["paired_shard"]["pins"])
                if variant == "off":
                    self.assertEqual(actual, spec)
            self.assertEqual(original, previous)

    def test_changed_parent_pin_and_invalid_arm_fail_before_sealing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = self.fixture(root)
            with self.assertRaises(ValueError):
                revised_public(plan, root, "unknown", "v26a-fixture")
            for cap in (True, 0, 4, 1.5):
                with self.assertRaises(ValueError):
                    revised_public(plan, root, "all", "v26a-fixture", cap)
            plan["pins"]["spec.json"] = "changed"
            with self.assertRaises(ValueError):
                revised_public(plan, root, "all", "v26a-fixture")

    def test_cap_one_is_pinned_on_both_shards_without_changing_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = self.fixture(root)
            previous = copy.deepcopy(original)
            result = revised_public(original, root, "all", "v26a-fixture-cap1", 1)
            for shard in (result, result["paired_shard"]):
                raw = base64.b64decode(shard["files"]["spec.json"])
                self.assertEqual(json.loads(raw)["controller"]["max_recovery_calls"], 1)
                self.assertEqual(digest(raw), shard["pins"]["spec.json"])
            self.assertEqual(original, previous)

    def test_evaluation_uses_original_manifest_and_excludes_other_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.zlib"
            pairs = {
                "g1-evaluation/manifest.json": encoded({"files_sha256": {}}),
                "pools/private.jsonl": encoded({"do_not_include": True}),
            }
            path.write_bytes(
                zlib.compress(json.dumps({n: v[0] for n, v in pairs.items()}).encode())
            )
            plan = {
                "external_assets": [
                    {"name": path.name, "sha256": digest(path.read_bytes())}
                ],
                "pins": {n: v[1] for n, v in pairs.items()},
                "config": {
                    "evaluation_spec": {
                        "evaluation_manifest_sha256": pairs[
                            "g1-evaluation/manifest.json"
                        ][1]
                    }
                },
            }
            self.assertEqual(
                set(evaluation_asset(plan, path)), {"g1-evaluation/manifest.json"}
            )
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                evaluation_asset(plan, path)

    def test_a152_worker_rejects_labels_bad_pins_and_changed_contract(self):
        content, pin = encoded({})
        plan = {
            "authorization": "USER-APPROVED v26-A A3",
            "training": False,
            "promotion": False,
            "samples": 152,
            "hard_wall_seconds": 5400,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "files": {"fixture": content},
            "pins": {"fixture": pin},
        }
        validate(plan)
        for key, value in (
            ("training", True),
            ("samples", 151),
            ("final_states_uploaded", True),
            ("hard_wall_seconds", 5401),
        ):
            with self.assertRaises(ValueError):
                validate({**plan, key: value})
        for name in ("scoring.jsonl", "pools/labels.jsonl", "../outside", "/outside"):
            with self.assertRaises(ValueError):
                validate({**plan, "files": {name: content}, "pins": {name: pin}})
        with self.assertRaises(ValueError):
            validate({**plan, "pins": {"fixture": "changed"}})


if __name__ == "__main__":
    unittest.main()
