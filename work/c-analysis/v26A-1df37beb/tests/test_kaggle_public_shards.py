import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from kaggle_public_shards import (
    merge_actual_shards,
    prepare_full_public,
    prepare_public_subset,
    prepare_shard,
    shard_ids,
)


class KagglePublicShardTests(unittest.TestCase):
    def test_prepare_copies_only_selected_inputs_and_keeps_environments_opaque(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "source/public_test"
            (data / "audio").mkdir(parents=True)
            (data / "zaic_tools").mkdir()
            (data / "zaic_tools/__init__.py").write_text("# synthetic runtime\n")
            (data / "zaic_tools/.DS_Store").write_bytes(b"Finder metadata")
            rows = []
            for i in range(4):
                sid = f"synthetic-{i}"
                rows.append({"id": sid, "audio": f"audio/{i}.wav", "history": []})
                (data / f"audio/{i}.wav").write_bytes(b"synthetic audio")
                state = data / "public_test_environment" / sid / "state.json"
                state.parent.mkdir(parents=True)
                state.write_text('{"opaque":true}')
                (state.parent / ".DS_Store").write_bytes(b"Finder metadata")
            (data / "public_test.jsonl").write_text(
                "".join(json.dumps(row) + "\n" for row in rows)
            )
            (data / "public_test_tools_catalog.json").write_text('{"apps":[]}')
            (data / "sample_submission.jsonl").write_text('{"id":"synthetic"}\n')
            read_text = Path.read_text

            def guarded_read(path, *args, **kwargs):
                if "public_test_environment" in path.parts:
                    raise AssertionError("Do not decode hidden environment contents")
                return read_text(path, *args, **kwargs)

            with patch.object(Path, "read_text", guarded_read):
                report = prepare_shard(root / "source", root / "shard", 1)
                full = prepare_full_public(root / "source", root / "full")
                subset = prepare_public_subset(
                    root / "source", root / "subset", ["synthetic-3", "synthetic-0"]
                )
            self.assertEqual(subset["samples"], 2)
            for prepared in ("shard", "full", "subset"):
                self.assertEqual(list((root / prepared).rglob(".DS_Store")), [])
            self.assertEqual(
                sorted(p.name for p in (root / "subset/public_test/audio").iterdir()),
                ["0.wav", "3.wav"],
            )
            for ids in (["missing"], ["synthetic-0", "synthetic-0"], []):
                with self.assertRaisesRegex(ValueError, "slice membership"):
                    prepare_public_subset(root / "source", root / "invalid-subset", ids)
            self.assertEqual(full["count"], 1)
            self.assertEqual(full["samples"], 4)
            self.assertEqual(
                [
                    json.loads(line)["id"]
                    for line in (root / "full/public_test/public_test.jsonl")
                    .read_text()
                    .splitlines()
                ],
                [row["id"] for row in rows],
            )
            self.assertEqual(report["samples"], 2)
            self.assertEqual(
                sorted(p.name for p in (root / "shard/public_test/audio").iterdir()),
                ["2.wav", "3.wav"],
            )
            self.assertEqual(
                sorted(
                    p.name
                    for p in (
                        root / "shard/public_test/public_test_environment"
                    ).iterdir()
                ),
                ["synthetic-2", "synthetic-3"],
            )
            with self.assertRaisesRegex(ValueError, "existing"):
                prepare_shard(root / "source", root / "shard", 1)
            rows[2]["label"] = {}
            (data / "public_test.jsonl").write_text(
                "".join(json.dumps(row) + "\n" for row in rows)
            )
            with self.assertRaisesRegex(ValueError, "supervision"):
                prepare_shard(root / "source", root / "forbidden", 1)
            self.assertFalse((root / "forbidden").exists())
            with self.assertRaisesRegex(ValueError, "supervision"):
                prepare_full_public(root / "source", root / "forbidden-full")

    def fixture(self):
        ids = [f"synthetic-{i}" for i in range(7)]
        gate = {
            "mode": "live-audio",
            "samples": 152,
            "status": "complete",
            "config": {
                "controller": {"timeout": 30},
                "device": {"gpu": "T4"},
                "package_sha256": "fixed",
            },
            "source_sha256": {"source": "fixed"},
            "models": {"llm": "fixed"},
        }
        shards = []
        for index in range(2):
            selected = shard_ids(ids, index)
            selection = {
                "index": index,
                "count": 2,
                "samples": len(selected),
                "dataset_sha256": f"input-{index}",
                "original_dataset_sha256": "public",
                "selection_sha256": hashlib.sha256(
                    "\n".join(selected).encode()
                ).hexdigest(),
            }
            run = copy.deepcopy(gate)
            run.update(
                mode="live-audio-test",
                samples=len(selected),
                dataset_sha256=selection["dataset_sha256"],
                selection_sha256=selection["selection_sha256"],
            )
            run["config"]["split"] = "public_test"
            predictions = [
                {
                    "id": sid,
                    "tool_calls": [
                        {"name": "synthetic.write", "arguments": {"value": index}}
                    ],
                    "state_hash": "actual",
                }
                for sid in selected
            ]
            traces = [
                {
                    "id": sid,
                    "executed_call_count": 1,
                    "timed_out": True,
                    "watchdog_seconds": 30,
                    "watchdog_kind": "spawn-process-sigkill",
                }
                for sid in selected
            ]
            shards.append(
                {
                    "selection": selection,
                    "run": run,
                    "predictions": predictions,
                    "traces": traces,
                }
            )
        report = {
            "provenance_verified": True,
            "samples": 152,
            "gate": {
                "passed": True,
                "reasons": [],
                "policy": "kaggle-only-v7",
                "reference_platform": "kaggle",
                "reference_run_fingerprint": "verified-reference",
            },
            "gate_run_fingerprint": hashlib.sha256(
                json.dumps(gate, sort_keys=True).encode()
            ).hexdigest(),
            "package_sha256": gate["config"]["package_sha256"],
            "configuration": copy.deepcopy(gate["config"]["controller"]),
            "runtime": copy.deepcopy(gate["config"]["device"]),
        }
        return shards, ids, gate, report

    def test_two_shards_cover_original_order_and_keep_timeout_calls(self):
        shards, ids, gate, report = self.fixture()
        predictions, traces = merge_actual_shards(shards, ids, gate, report)
        self.assertEqual([r["id"] for r in predictions], ids)
        self.assertEqual([len(r["tool_calls"]) for r in predictions], [1] * len(ids))
        self.assertTrue(all(t["timed_out"] for t in traces))
        self.assertEqual(predictions[0], shards[0]["predictions"][0])

    def test_v17_pass_requires_numeric_promotion_rule_and_exact_public_shards(self):
        shards, ids, gate, report = self.fixture()
        report["gate"]["policy"] = "v17-a152-public"
        report.update(
            delta={"delta_points": 1.0, "ci95": [-2.0, 4.0]},
            reference_empty=16,
            empty=18,
            timeouts=3,
            execution_errors=0,
            checks={"offline_replay_or_prompt_exception": True},
        )
        predictions, _ = merge_actual_shards(shards, ids, gate, report)
        self.assertEqual([r["id"] for r in predictions], ids)
        changes = [
            {"delta": {"delta_points": 0.99, "ci95": [-2.0, 4.0]}},
            {"delta": {"delta_points": 1.0, "ci95": [-2.0, 0.0]}},
            {"empty": 19},
            {"timeouts": 4},
            {"execution_errors": 1},
            {"reference_empty": None},
            {"checks": {"offline_replay_or_prompt_exception": False}},
        ]
        for change in changes:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "v17"):
                merge_actual_shards(shards, ids, gate, {**report, **change})
        changed = copy.deepcopy(shards)
        changed[1]["run"]["config"]["package_sha256"] = "different"
        with self.assertRaisesRegex(ValueError, "runtime"):
            merge_actual_shards(changed, ids, gate, report)

    def test_positive_v17_probe_is_explicit_and_keeps_failed_promotion_evidence(self):
        shards, ids, gate, report = self.fixture()
        report["gate"].update(
            policy="v17-a152-public", passed=False, reasons=["a152_delta_at_least_one"]
        )
        report.update(
            delta={"delta_points": 0.5, "ci95": [-2.0, 3.0]},
            reference_empty=16,
            empty=18,
            timeouts=3,
            execution_errors=0,
            checks={"offline_replay_or_prompt_exception": True},
        )
        original = copy.deepcopy(report)
        with self.assertRaises(ValueError):
            merge_actual_shards(shards, ids, gate, report)
        predictions, _ = merge_actual_shards(
            shards, ids, gate, report, allow_v17_probe=True
        )
        self.assertEqual([r["id"] for r in predictions], ids)
        self.assertEqual(report, original)
        failures = [
            {"delta": {"delta_points": gain, "ci95": [-2.0, 3.0]}}
            for gain in (-0.1, 0, 1.0)
        ] + [
            {"empty": 19},
            {"timeouts": 4},
            {"execution_errors": 1},
            {"checks": {"offline_replay_or_prompt_exception": False}},
            {"provenance_verified": False},
            {"gate_run_fingerprint": "wrong-run"},
            {"gate": {**report["gate"], "passed": True}},
            {"gate": {**report["gate"], "reasons": ["timeouts_at_most_three"]}},
            {"gate": {**report["gate"], "policy": "kaggle-only-v7"}},
        ]
        for change in failures:
            with self.subTest(change=change), self.assertRaises(ValueError):
                merge_actual_shards(
                    shards, ids, gate, {**report, **change}, allow_v17_probe=True
                )

    def test_missing_duplicate_reordered_or_runtime_drift_is_blocked(self):
        for kind in ("missing", "duplicate", "reverse", "runtime", "calls", "input"):
            shards, ids, gate, report = self.fixture()
            if kind == "missing":
                shards.pop()
            elif kind == "duplicate":
                shards[1] = copy.deepcopy(shards[0])
            elif kind == "reverse":
                shards[1]["predictions"].reverse()
            elif kind == "runtime":
                shards[1]["run"]["config"]["device"]["gpu"] = "different"
            elif kind == "calls":
                shards[1]["traces"][0]["executed_call_count"] = 2
            else:
                shards[1]["selection"]["original_dataset_sha256"] = "different"
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                merge_actual_shards(shards, ids, gate, report)

    def test_unresolved_error_or_state_is_blocked(self):
        for field in ("execution_error", "pending_tool_call", "watchdog_seconds"):
            shards, ids, gate, report = self.fixture()
            shards[0]["traces"][0][field] = 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                merge_actual_shards(shards, ids, gate, report)
        shards, ids, gate, report = self.fixture()
        shards[0]["predictions"][0]["state_hash"] = None
        with self.assertRaises(ValueError):
            merge_actual_shards(shards, ids, gate, report)

    def test_failed_gate_smoke_or_mismatched_measurement_cannot_release_public(self):
        for kind in ("failed", "smoke", "fingerprint", "runtime", "source"):
            shards, ids, gate, report = self.fixture()
            if kind == "failed":
                report["gate"]["passed"] = False
            elif kind == "smoke":
                report["samples"] = 20
            elif kind == "fingerprint":
                report["gate_run_fingerprint"] = "different"
            elif kind == "runtime":
                report["runtime"]["gpu"] = "different"
            else:
                gate["source_sha256"]["source"] = "changed-after-scoring"
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "gate"):
                merge_actual_shards(shards, ids, gate, report)

    def test_invalid_partition_never_selects_samples(self):
        for ids, index, count in [
            (["same", "same"], 0, 2),
            (["one"], 0, 2),
            (["a", "b"], 2, 2),
            (["a", "b"], 0, 3),
        ]:
            with self.assertRaises(ValueError):
                shard_ids(ids, index, count)
