import base64
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_continue import continuation, prepare, refresh_evaluation_asr
from v22_resume import locate_resume
from v22_training import fingerprint, sha

from lifemate.run_io import atomic_json


class ContinuationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.plan = {
            "job": "first-segment",
            "smoke": False,
            "config": {
                "arm": {"epochs": 3, "time_cap_hours": 22},
                "pool_pins": {"GOLD_DEV": "pinned-pool"},
                "planned_updates": 900,
            },
            "files": {"scripts/v22_worker.py": "retained-code"},
        }
        config = self.plan["config"]
        state = {
            "epoch": 1,
            "cursor": 30,
            "sources_seen": 1208,
            "fingerprint": fingerprint(config["arm"], config["pool_pins"]),
        }
        atomic_json(self.root / "fit/latest.json", {**state, "checkpoint": "latest"})
        self.checkpoint = self.root / "fit/checkpoints/latest"
        atomic_json(self.checkpoint / "training.json", {"state": state})
        self.receipt = {
            "fingerprint": state["fingerprint"],
            "next_position": {k: state[k] for k in ("epoch", "cursor", "sources_seen")},
            "files_sha256": {"training.json": sha(self.checkpoint / "training.json")},
        }
        atomic_json(self.checkpoint / "resume-receipt.json", self.receipt)
        atomic_json(self.root / "wall-result.json", {"elapsed_seconds": 39500})

    def test_continuation_preserves_schedule_data_cursor_and_prior_budget(self):
        original = copy.deepcopy(self.plan)
        result = continuation(self.plan, self.root, "second-segment")
        self.assertEqual(self.plan, original)
        self.assertEqual(result["files"], original["files"])
        self.assertEqual(result["config"]["pool_pins"], {"GOLD_DEV": "pinned-pool"})
        self.assertEqual(result["config"]["planned_updates"], 900)
        self.assertEqual(result["config"]["charged_seconds"], 39500)
        self.assertEqual(result["resume"]["next_position"]["cursor"], 30)
        self.assertEqual(result["hard_wall_seconds"], 39600)
        self.plan["config"]["charged_seconds"] = 39000
        self.assertEqual(
            continuation(self.plan, self.root, "last-segment")["hard_wall_seconds"],
            700,
        )
        self.plan["config"]["charged_seconds"] = 40000
        with self.assertRaisesRegex(ValueError, "time cap"):
            continuation(self.plan, self.root, "over-budget")

    def test_cursor_tampering_cannot_restart_or_skip_sources(self):
        path = self.root / "fit/latest.json"
        latest = json.loads(path.read_text())
        latest["cursor"] = 0
        atomic_json(path, latest)
        with self.assertRaisesRegex(ValueError, "cursor"):
            continuation(self.plan, self.root, "repeated-sources")

    def test_larger_segment_request_still_respects_legacy_pilot_budget(self):
        self.plan["pilot_continuation"] = {
            "segment_seconds": 39600,
            "pilot_elapsed_seconds": 2000,
        }
        atomic_json(self.root / "wall-result.json", {"elapsed_seconds": 200})
        result = continuation(self.plan, self.root, "next", segment_seconds=14 * 3600)
        self.assertEqual(result["hard_wall_seconds"], 37400)
        self.assertEqual(
            result["pilot_continuation"]["continuation_elapsed_seconds"], 200
        )

    def test_invalid_segment_caps_are_rejected(self):
        for seconds in (True, 0, -1, 14 * 3600 + 1, 39600.5, float("nan")):
            with self.subTest(seconds=seconds), self.assertRaises(ValueError):
                continuation(self.plan, self.root, "next", segment_seconds=seconds)

    def test_shared_input_can_prepare_the_next_segment_without_old_staging(self):
        worker = b"pass\n"
        payloads = {"scripts/v22_worker.py": worker, "pools/GOLD_DEV.jsonl": b"{}\n"}
        self.plan.update(
            authorization="USER-APPROVED v22-A",
            training=True,
            hard_wall_seconds=39600,
            files={k: base64.b64encode(v).decode() for k, v in payloads.items()},
            pins={k: hashlib.sha256(v).hexdigest() for k, v in payloads.items()},
        )
        assets = self.root / "shared"
        shared = externalize(self.plan, assets)
        path = self.root / "parent-plan.json"
        atomic_json(path, shared)
        output = self.root / "second-segment"
        result = prepare(path, self.root, output)
        self.assertTrue(result["passed"])
        self.assertFalse(result["weights_downloaded"])
        following = json.loads((output / "plan.local.json").read_text())
        self.assertEqual(following["external_assets"], shared["external_assets"])
        self.assertEqual(expand_assets(following, assets)["files"], self.plan["files"])
        self.assertEqual((output / "input/v22-worker.py").read_bytes(), worker)
        self.assertEqual(following["resume"]["next_position"]["cursor"], 30)

    def test_collapse_history_survives_notebook_boundaries(self):
        self.plan["config"]["prior_probes"] = [
            {"complete": True, "value": 80, "timeouts": 0, "sources_seen": 0},
            {"complete": True, "value": 40, "timeouts": 0, "sources_seen": 480},
        ]
        atomic_json(
            self.root / "fit/evaluation/c00000960/H20.summary.json",
            {"complete": True, "value": 40, "timeouts": 0, "sources_seen": 960},
        )
        with self.assertRaisesRegex(ValueError, "probe stop"):
            continuation(self.plan, self.root, "closed-arm")

    def asr_fixture(self):
        metadata = self.root / "selected-asr"
        metadata.mkdir()
        values = {
            "config.json": b'{"model_type":"whisper"}',
            "preprocessor_config.json": b'{"feature_size":80}',
        }
        for name, value in values.items():
            (metadata / name).write_bytes(value)
        record = self.root / "selected-asr.json"
        atomic_json(
            record,
            {
                "name": "selected-ASR",
                "kind": "whisper",
                "files_sha256": {
                    **{k: hashlib.sha256(v).hexdigest() for k, v in values.items()},
                    "model.safetensors": "retained-remotely",
                },
            },
        )
        payloads = {
            "scripts/v22_worker.py": b"pass\n",
            "pools/GOLD_DEV.jsonl": b"unchanged training sources\n",
            "asr/config.json": b"old config",
            "asr/chat_template.jinja": b"old template",
            "g1-evaluation/manifest.json": b"unchanged evaluation panel",
        }
        plan = copy.deepcopy(self.plan)
        plan.update(
            authorization="USER-APPROVED v22-A",
            training=True,
            hard_wall_seconds=39600,
            init_spec={"adapter": "unchanged-LLM"},
            files={k: base64.b64encode(v).decode() for k, v in payloads.items()},
            pins={k: hashlib.sha256(v).hexdigest() for k, v in payloads.items()},
        )
        plan["config"].update(
            asr_name="ASR2",
            asr_kind="qwen",
            evaluation_spec={"adapter": "unchanged-LLM", "asr_sha256": {}},
        )
        return plan, record, metadata

    def test_asr_change_preserves_exact_resume_and_all_training_assets(self):
        plan, record, metadata = self.asr_fixture()
        for shared in (False, True):
            with self.subTest(shared=shared):
                assets = self.root / "shared"
                parent = externalize(plan, assets) if shared else plan
                original = copy.deepcopy(parent)
                path = self.root / "parent-plan.json"
                atomic_json(path, parent)
                output = self.root / ("shared-next" if shared else "inline-next")
                prepare(
                    path,
                    self.root,
                    output,
                    asr_record=record,
                    asr_metadata=metadata,
                    shared_inputs=assets if shared else None,
                )
                following = json.loads((output / "plan.local.json").read_text())
                expected = continuation(parent, self.root, output.name)
                self.assertEqual(following["resume"], expected["resume"])
                self.assertEqual(following["init_spec"], parent["init_spec"])
                changed = {
                    "asr_name",
                    "asr_kind",
                    "asr_source_record_sha256",
                    "evaluation_spec",
                }
                self.assertEqual(
                    {k: v for k, v in following["config"].items() if k not in changed},
                    {k: v for k, v in expected["config"].items() if k not in changed},
                )
                expanded = expand_assets(following, assets) if shared else following
                for name, value in plan["files"].items():
                    if not name.startswith("asr/"):
                        self.assertEqual(expanded["files"][name], value)
                        self.assertEqual(expanded["pins"][name], plan["pins"][name])
                self.assertNotIn("asr/chat_template.jinja", expanded["files"])
                self.assertNotIn("asr/model.safetensors", expanded["files"])
                self.assertEqual(following["config"]["asr_kind"], "whisper")
                self.assertEqual(
                    base64.b64decode(expanded["files"]["asr/config.json"]),
                    (metadata / "config.json").read_bytes(),
                )
                self.assertEqual(
                    locate_resume(
                        self.root / "fit", following["resume"], following["config"]
                    ),
                    self.checkpoint.resolve(),
                )
                self.assertEqual(parent, original)
                if shared:
                    self.assertEqual(
                        expand_assets(parent, assets)["files"], plan["files"]
                    )

    def test_asr_refresh_requires_available_pinned_metadata_and_shared_assets(self):
        plan, record, metadata = self.asr_fixture()
        original = copy.deepcopy(plan)
        refresh_evaluation_asr(plan, record, metadata)
        self.assertEqual(plan, original)
        assets = self.root / "shared"
        shared = externalize(plan, assets)
        with self.assertRaisesRegex(ValueError, "shared inputs"):
            refresh_evaluation_asr(shared, record, metadata)
        (metadata / "config.json").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "differs from B's"):
            refresh_evaluation_asr(plan, record, metadata)
        with self.assertRaisesRegex(ValueError, "both"):
            prepare(
                self.root / "absent-plan.json",
                self.root,
                self.root / "unused",
                asr_record=record,
            )
        plan["files"]["pools/GOLD_DEV.jsonl"] = base64.b64encode(b"changed").decode()
        with self.assertRaisesRegex(ValueError, "sealed pin"):
            refresh_evaluation_asr(plan, record, metadata)


if __name__ == "__main__":
    unittest.main()
