import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import test_kaggle_public_gate as fixtures
import test_kaggle_public_shards as shard_fixtures
from kaggle_public_gate import frozen_backend_plan
from kaggle_public_shards import merge_actual_shards, require_public_reference
from retrieval_public_gate import (
    fingerprint,
    load_retrieval_reference,
    public_reference,
    require_retrieval_backend,
    require_retrieval_traces,
    select_retrieval_snapshot,
)
from score_retrieval_audio import expected_pin

ARM = "main-mmr-quota"


def fixture(root):
    notebook, record, run, _, package = fixtures.PublicGateTests().fixture(
        root, "cuda_exact_cache.py", "float16"
    )
    meta = json.loads((package / "package.json").read_text())
    for name in (
        "retrieval_submission_entrypoint.py",
        "l10_dynamic_fewshot.py",
        "p11_mmr_quota.py",
    ):
        source = package / "scripts" / name
        source.write_text("# synthetic retrieval fixture\n")
        meta["files_sha256"]["scripts/" + name] = hashlib.sha256(
            source.read_bytes()
        ).hexdigest()
    meta["retrieval_arms"] = ["main-e5", ARM]
    meta["fewshot"] = {"runtime_pin": {"hash": "synthetic-bank"}}
    (package / "package.json").write_text(json.dumps(meta))
    record["frozen_package_sha256"] = hashlib.sha256(
        (package / "package.json").read_bytes()
    ).hexdigest()
    meta["template_sha256"] = record["frozen_package_sha256"]
    record.update(
        status="COMPLETE",
        stages=[{"phase": "audio152", "samples": 152, "arms": ["main-e5", ARM]}],
        best_snapshot={"id": "synthetic-gate", "controller": "native"},
    )
    run["source_sha256"] = copy.deepcopy(meta["files_sha256"])
    control_run = copy.deepcopy(run)
    control_run["finished_at"] = "control-complete"
    stages = {
        "main-e5": {
            "samples": 152,
            "score": 27.4,
            "timeouts": 3,
            "execution_errors": 0,
            "empty_full_score": 6,
            "provenance_verified": True,
        },
        ARM: {
            "samples": 152,
            "score": 30.4,
            "timeouts": 2,
            "execution_errors": 0,
            "empty_full_score": 5,
            "provenance_verified": True,
        },
    }
    report = public_reference(
        record,
        meta,
        ARM,
        run,
        control_run,
        stages,
        {"samples": 152, "delta_points": 3, "ci95": [-0.2, 6.2]},
        expected_pin(meta, ARM),
    )
    return notebook, record, run, report, package


def write_results(job, record, run, report):
    directory = job / "results/paired-retrieval"
    directory.mkdir(parents=True, exist_ok=True)
    for arm, stage in (
        ("main-e5", report["retrieval"]["control"]),
        (ARM, report["retrieval"]["candidate"]),
    ):
        stage["artifacts_sha256"] = {}
        for suffix in (".jsonl", ".traces.jsonl", ".run.json", ".summary.json"):
            value = copy.deepcopy(run) if suffix == ".run.json" else {}
            if arm == "main-e5" and suffix == ".run.json":
                value["finished_at"] = "control-complete"
            path = directory / f"audio152-{arm}{suffix}"
            path.write_text(json.dumps(value))
            stage["artifacts_sha256"][path.name] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    (job / "run.json").write_text(json.dumps(record))
    scored = {
        "id": record["id"],
        "platform": "kaggle",
        "runtime_verified": True,
        "job_sha256": hashlib.sha256((job / "run.json").read_bytes()).hexdigest(),
        "package_sha256": report["package_sha256"],
        "public_references": {ARM: report},
    }
    path = job / "score.json"
    path.write_text(json.dumps(scored))
    return path


class RetrievalPublicGateTests(unittest.TestCase):
    def test_frozen_backend_selects_retained_arm_without_changing_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = fixture(Path(tmp))
            before = copy.deepcopy(args[1:4])
            plan = frozen_backend_plan(*args)
            require_retrieval_backend(plan, args[3])
            self.assertEqual(plan["retrieval_arm"], ARM)
            self.assertEqual(plan["cuda_dtype"], "float16")
            self.assertEqual(args[1:4], before)
            for changes in (
                {"retrieval_arm": "main-e5"},
                {"entrypoint": "scripts/cuda_exact_cache.py"},
                {"gate_run_fingerprint": "other-run"},
            ):
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    require_retrieval_backend({**plan, **changes}, args[3])

    def test_rejects_failed_partial_or_inconsistent_measurements(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, _, run, report, _ = fixture(Path(tmp))
            for change in (
                "gain",
                "empty",
                "timeout",
                "error",
                "partial",
                "unverified",
                "fingerprint",
                "runtime",
                "running",
                "wrong-control",
                "nan",
            ):
                changed_run, changed = copy.deepcopy((run, report))
                proof = changed["retrieval"]
                candidate = proof["candidate"]
                if change == "gain":
                    candidate["score"] = 28.4
                    proof["paired"]["delta_points"] = 1
                elif change == "empty":
                    candidate["empty_full_score"] = 3
                elif change == "timeout":
                    candidate["timeouts"] = 4
                elif change == "error":
                    candidate["execution_errors"] = 1
                elif change == "partial":
                    candidate["samples"] = 151
                elif change == "unverified":
                    candidate["provenance_verified"] = False
                elif change == "fingerprint":
                    changed["gate_run_fingerprint"] = "other"
                elif change == "runtime":
                    changed["runtime"] = {}
                elif change == "running":
                    changed_run["status"] = "running"
                    changed["gate_run_fingerprint"] = fingerprint(changed_run)
                elif change == "wrong-control":
                    proof["control_run_fingerprint"] = "other"
                else:
                    proof["paired"]["delta_points"] = float("nan")
                with self.subTest(change=change), self.assertRaises(ValueError):
                    require_public_reference(changed_run, changed)

    def test_policy_source_or_best_drift_blocks_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = fixture(Path(tmp))
            record, report = args[1], args[3]
            best = {
                **record["best_snapshot"],
                "id": "synthetic-retained",
                "retrieval": {
                    "arm": ARM,
                    "reference_job": record["id"],
                    "gate_run_fingerprint": report["gate_run_fingerprint"],
                },
            }
            self.assertEqual(select_retrieval_snapshot(record, best, report), best)
            for change in ({"retrieval": {}}, {"controller": "different"}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    select_retrieval_snapshot(record, {**best, **change}, report)
            report["retrieval"]["pin"]["mmr_lambda"] = 0.5
            with self.assertRaisesRegex(ValueError, "measured package"):
                frozen_backend_plan(*args)

    def test_exact_terminal_artifacts_required(self):
        for change in (None, "artifact", "job", "score", "swapped-arm"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                _, record, run, report, _ = fixture(root)
                path = write_results(root, record, run, report)
                if change == "artifact":
                    artifact = root / f"results/paired-retrieval/audio152-{ARM}.jsonl"
                    artifact.write_text("changed")
                elif change == "job":
                    record["status"] = "RUNNING"
                    (root / "run.json").write_text(json.dumps(record))
                elif change in {"score", "swapped-arm"}:
                    scored = json.loads(path.read_text())
                    if change == "score":
                        scored["job_sha256"] = "different"
                    else:
                        scored["public_references"][ARM]["retrieval"]["arm"] = (
                            "main-quota"
                        )
                    path.write_text(json.dumps(scored))
                if change is None:
                    self.assertEqual(
                        load_retrieval_reference(root, path, ARM), (run, report)
                    )
                else:
                    with self.assertRaises(ValueError):
                        load_retrieval_reference(root, path, ARM)

    def test_public_traces_block_silent_e5_fallback_and_keep_timeout_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, _, run, report, _ = fixture(Path(tmp))
            traces = [
                {
                    "id": "one",
                    "retrieval_arm": ARM,
                    "retrieval_pin": report["retrieval"]["pin"],
                }
            ]
            require_retrieval_traces(traces, report, 1)
            for changed in (
                [{"id": "one"}],
                traces * 2,
                [{**traces[0], "retrieval_arm": "main-e5"}],
            ):
                with self.assertRaises(ValueError):
                    require_retrieval_traces(changed, report, 1)
            shards, ids, _, _ = shard_fixtures.KagglePublicShardTests().fixture()
            for shard in shards:
                shard["run"].update(
                    source_sha256=run["source_sha256"], models=run["models"]
                )
                shard["run"]["config"].update(copy.deepcopy(run["config"]))
                shard["run"]["config"]["split"] = "public_test"
            predictions, _ = merge_actual_shards(shards, ids, run, report)
            self.assertTrue(all(p["tool_calls"] for p in predictions))
            shards[0]["traces"][0].update(retrieval_arm="main-e5", retrieval_pin={})
            with self.assertRaisesRegex(ValueError, "retained retrieval policy"):
                merge_actual_shards(shards, ids, run, report)
