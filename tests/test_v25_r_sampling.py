import base64
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from v21_noise import CURRENT_PREFIX
from v22_assets import externalize
from v22_jobs import digest
from v23_synth_hold import encoded
from v25_r_rollouts import inference_rows, ordered_tasks, prepare, validate_plan
from v25_r_score import classify, summarize, trajectory_length
from v25_r_tasks import (
    noisy_visible,
    quality_eligible,
    select_synthetic,
    synthetic_view,
    write_bundle,
)
from v25_sampling import rollout_seed, sampling_options


class RewardSamplingTests(unittest.TestCase):
    def test_prepared_sampler_restores_external_parent_code_in_isolation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reference = root / "parent" / "launch"
            reference.mkdir(parents=True)
            payloads = {
                "scripts/v20_g1_evaluate.py": b"CHECKED = 'sealed-parent'\n",
                "scripts/runtime_fixture.py": (
                    b"from v20_g1_evaluate import CHECKED\n"
                    b"assert CHECKED == 'sealed-parent'\n"
                ),
                "src/lifemate/__init__.py": b"",
                "g1-evaluation/fixture.json": b"{}",
                "pools/fixture.jsonl": b"{}\n",
            }
            parent = externalize(
                {
                    "files": {
                        name: base64.b64encode(raw).decode()
                        for name, raw in payloads.items()
                    },
                    "pins": {name: digest(raw) for name, raw in payloads.items()},
                    "model": {},
                    "packages": {},
                    "config": {
                        "fixed_fit_spec": {
                            "alpha": 1,
                            "inference_transform": "untied-merge-cache-i10",
                        }
                    },
                },
                reference.parent / "shared-assets",
            )
            raw = json.dumps(parent).encode()
            (reference / "plan.local.json").write_bytes(raw)
            (reference / "cpu-preflight.json").write_text(
                json.dumps(
                    {
                        "plan_sha256": digest(raw),
                        "required_private_datasets": [],
                    }
                )
            )
            tasks = root / "tasks"
            write_bundle(tasks, {"gold.jsonl": b""}, [], [], {}, {}, "train")
            output = root / "sampler" / "launch"
            prepare(root, reference, tasks, output, 0)
            sealed = json.loads((output / "plan.local.json").read_text())
            self.assertFalse(
                any(
                    name.startswith(("g1-evaluation/", "pools/"))
                    for name in sealed["pins"]
                )
            )
            runtime = root / "isolated"
            for name, value in sealed["files"].items():
                path = runtime / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(base64.b64decode(value, validate=True))
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    "import sys; sys.path.insert(0,sys.argv[1]); import runtime_fixture",
                    str(runtime / "scripts"),
                ],
                cwd=runtime,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            asset = (
                reference.parent
                / "shared-assets"
                / parent["external_assets"][0]["name"]
            )
            asset.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "differs from its pin"):
                prepare(root, reference, tasks, root / "changed" / "launch", 0)

    def test_greedy_is_unchanged_and_samples_have_distinct_reproducible_seeds(self):
        self.assertEqual(sampling_options(0), {"do_sample": False})
        self.assertEqual(rollout_seed("train_fixture", 0), 2026)
        self.assertEqual(len({rollout_seed("train_fixture", i) for i in range(4)}), 4)
        for i in range(1, 4):
            self.assertEqual(
                rollout_seed("train_fixture", i), rollout_seed("train_fixture", i)
            )
            self.assertNotEqual(
                rollout_seed("train_other", i), rollout_seed("train_fixture", i)
            )
            self.assertEqual(
                sampling_options(i),
                {"do_sample": True, "temperature": 0.8, "top_p": 0.95, "top_k": 0},
            )
        for index in (-1, 4, True, 1.0):
            with self.assertRaises(ValueError):
                sampling_options(index)
        with self.assertRaises(ValueError):
            rollout_seed("public_invented", 1)

    def test_cross_fit_replaces_every_user_turn_and_cannot_fall_back_to_gold(self):
        original = {
            "id": "train_fixture",
            "context": {},
            "history": [
                {"role": "user", "audio_text": "clean earlier", "audio": "a.wav"},
                {"role": "assistant", "text": "Done."},
            ],
            "audio_text": "clean current",
            "label": {"final_state": {}},
        }
        noisy = {
            "parent_id": original["id"],
            "messages": [
                {"role": "user", "content": "noisy earlier"},
                {"role": "assistant", "content": "Done."},
                {"role": "user", "content": CURRENT_PREFIX + "noisy current"},
            ],
        }
        before = copy.deepcopy(original)
        result = noisy_visible(original, noisy)
        self.assertEqual(result["audio_text"], "noisy current")
        self.assertEqual(
            result["history"][0], {"role": "user", "audio_text": "noisy earlier"}
        )
        self.assertNotIn("label", result)
        self.assertEqual(original, before)
        for bad in (
            {**noisy, "parent_id": "another"},
            {**noisy, "function_masked": True},
            {**noisy, "messages": noisy["messages"][-1:]},
        ):
            with self.assertRaises(ValueError):
                noisy_visible(original, bad)
        noisy["messages"][-1]["content"] = CURRENT_PREFIX
        with self.assertRaisesRegex(ValueError, "fallback"):
            noisy_visible(original, noisy)

    def test_synthetic_selection_preserves_all_measured_failures_and_rotates_tools(
        self,
    ):
        rows = [
            {
                "id": f"invented_{tool}_{i}",
                "validation_row": {"meta": {"target_tool": tool}},
            }
            for tool in ("a", "b", "c")
            for i in range(5)
        ]
        hard = {"invented_a_4", "invented_a_3"}
        selected = select_synthetic(rows, hard, 9)
        self.assertEqual({r["id"] for r in selected[:2]}, hard)
        counts = {
            tool: sum(
                r["validation_row"]["meta"]["target_tool"] == tool for r in selected
            )
            for tool in ("a", "b", "c")
        }
        self.assertEqual(counts, {"a": 3, "b": 3, "c": 3})
        with self.assertRaises(ValueError):
            select_synthetic(rows, {"unobserved_unknown"}, 9)

    def test_synthetic_noisy_fixture_uses_accepted_speech_and_keeps_labels(self):
        row = {
            "id": "invented:noisy",
            "parent_id": "invented",
            "messages": [
                {"role": "user", "content": "heard earlier"},
                {"role": "assistant", "content": "Done."},
                {"role": "user", "content": CURRENT_PREFIX + "heard current"},
            ],
            "validation_row": {
                "context": {},
                "history": [
                    {"role": "user", "audio_text": "clean earlier"},
                    {"role": "assistant", "text": "Done."},
                ],
                "audio_text": "clean current",
                "label": {"tool_calls": [{"name": "invented.read", "arguments": {}}]},
                "environment": {"invented": {"items": []}},
                "state_hash_final": "unchanged",
            },
        }
        before = copy.deepcopy(row)
        changed = synthetic_view(row)
        fixture = changed["validation_row"]
        self.assertEqual(fixture["audio_text"], "heard current")
        self.assertEqual(fixture["history"][0]["audio_text"], "heard earlier")
        for key in ("context", "label", "environment", "state_hash_final"):
            self.assertEqual(fixture[key], before["validation_row"][key])
        self.assertEqual(row, before)
        row["messages"][-1]["content"] = "missing required prefix"
        with self.assertRaises(ValueError):
            synthetic_view(row)

    def test_quality_exclusions_remove_bad_views_or_whole_source_groups(self):
        clean = {"id": "invented", "parent_id": "invented"}
        noisy = {**clean, "id": "invented:noisy"}
        self.assertTrue(quality_eligible(clean, {"invented:noisy"}))
        self.assertFalse(quality_eligible(noisy, {"invented:noisy"}))
        self.assertFalse(quality_eligible(noisy, {"invented"}))
        self.assertFalse(quality_eligible(clean, {"invented"}))
        with self.assertRaises(ValueError):
            quality_eligible({**clean, "parent_id": "public_invented"}, set())

    def test_tasks_have_disjoint_gpu_shards_and_labels_remain_outside_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "tasks"
            rows = [
                {
                    "id": f"train_fixture_{i}",
                    "context": {},
                    "history": [],
                    "audio_text": "invented",
                }
                for i in range(9)
            ]
            tasks = [
                {
                    "id": r["id"],
                    "source_id": r["id"],
                    "pool": "train",
                    "view": "gold",
                    "known_hard": i % 2 == 1,
                }
                for i, r in enumerate(rows)
            ]
            hashes = {r["id"]: "initial" for r in rows}
            write_bundle(
                output,
                {"gold.jsonl": b"".join(encoded(r) for r in rows)},
                [{"id": r["id"], "label": {}} for r in rows],
                tasks,
                hashes,
                {},
                "train",
            )
            shards = [
                [r["id"] for r in inference_rows(output / "bundle", i)[0]]
                for i in range(4)
            ]
            combined = [sid for shard in shards for sid in shard]
            self.assertEqual(len(combined), len(set(combined)))
            self.assertEqual(set(combined), set(hashes))
            self.assertTrue((output / "scoring.local.jsonl").exists())
            ordered = ordered_tasks(tasks)
            self.assertTrue(all(t["known_hard"] for t in ordered[:4]))
            (output / "bundle/scoring.jsonl").write_text("{}")
            with self.assertRaisesRegex(ValueError, "label-free"):
                inference_rows(output / "bundle", 0)

    def test_incomplete_or_unobserved_rollouts_cannot_be_training_targets(self):
        self.assertEqual(classify([0, 0, 0, 0]), "all_fail")
        self.assertEqual(classify([0.5, 0.5, 1, 0]), "fixable")
        self.assertEqual(classify([1, 0, 0, 0]), "greedy_solved")
        for scores in ([0, 0, 0, None], [None, 1, 1, 1], [0, 1], []):
            self.assertEqual(classify(scores), "unobserved")
        with self.assertRaises(ValueError):
            classify([float("nan"), 1, 0, 0])
        tasks = [{"id": f"task{i}", "source_id": f"source{i}"} for i in range(4)]
        values = [[0, 1, 0, 0], [0, 0, 0, 0], [1, 0, 0, 0], [0, 1, None, None]]
        outcomes = {
            task["id"]: {
                str(i): {"reward": v} for i, v in enumerate(scores) if v is not None
            }
            for task, scores in zip(tasks, values, strict=True)
        }
        report = summarize(tasks, outcomes)
        self.assertEqual(
            [
                report[k]
                for k in (
                    "complete_tasks",
                    "fixable",
                    "all_fail",
                    "greedy_solved",
                    "unobserved",
                )
            ],
            [3, 1, 1, 1, 1],
        )
        self.assertEqual(report["fixable_share"], 1 / 3)

    def test_sampling_plan_preserves_parent_and_budget_and_excludes_labels(self):
        plan = {
            "authorization": "USER-APPROVED v25-D R sampling",
            "training": False,
            "hard_wall_seconds": 7200,
            "sampling_total_wall_seconds": 28800,
            "job_index": 0,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
            "spec": {"alpha": 1, "inference_transform": "untied-merge-cache-i10"},
            "pins": {},
        }
        validate_plan(plan)
        for changes in (
            {"hard_wall_seconds": 7201},
            {"sampling_total_wall_seconds": 28801},
            {"training": True},
            {"job_index": 2},
            {"job_index": True},
            {"pins": {"tasks/scoring.jsonl": "secret"}},
            {"tool_cards": {"path": "cards.json"}},
        ):
            with self.assertRaises(ValueError):
                validate_plan({**plan, **changes})

    def test_shortest_trajectory_does_not_count_batched_model_output_twice(self):
        trace = {
            "trace": [
                {"step": 0, "model_output": "abc"},
                {"step": 0, "model_output": "abc"},
                {"step": 1, "model_output": "de"},
            ]
        }
        self.assertEqual(trajectory_length(trace, []), 5)

    @unittest.skipUnless(
        os.environ.get("LIFEMATE_DATA_ROOT"), "requires local train kit"
    )
    def test_real_toolenv_rewards_reject_forged_hash_and_keep_partial_group_unobserved(
        self,
    ):
        from lifemate.data import read_jsonl
        from lifemate.run_io import atomic_json

        root = Path(os.environ["LIFEMATE_DATA_ROOT"])
        original = next(
            r
            for r in read_jsonl(root / "train/train.jsonl")
            if r["label"]["tool_calls"]
        )
        probe = """import json,sys
from pathlib import Path
from lifemate.data import load_runtime,read_jsonl
root=Path(sys.argv[1])
row=next(r for r in read_jsonl(root/'train/train.jsonl') if r['label']['tool_calls'])
env=load_runtime(root,'train').ToolEnv('train',row['id'],root=root)
initial=env.get_state_hash()
for call in row['label']['tool_calls']:env.call(call['name'],call['arguments'])
print(json.dumps([initial,env.get_state_hash()]))
"""
        initial_hash, final_hash = json.loads(
            subprocess.run(
                [sys.executable, "-c", probe, str(root)],
                check=True,
                capture_output=True,
                text=True,
            ).stdout
        )
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            tasks_path = directory / "tasks"
            rows, tasks, labels, hashes = [], [], [], {}
            files = {
                "data/train/train_tools_catalog.json": (
                    root / "train/train_tools_catalog.json"
                ).read_bytes()
            }
            for p in (root / "train/zaic_tools").rglob("*.py"):
                files[
                    "data/train/zaic_tools/"
                    + p.relative_to(root / "train/zaic_tools").as_posix()
                ] = p.read_bytes()
            for i in range(2):
                sid = original["id"] + f":r-test-{i}"
                rows.append(
                    {
                        **{
                            k: original[k] for k in ("context", "history", "audio_text")
                        },
                        "id": sid,
                    }
                )
                tasks.append(
                    {
                        "id": sid,
                        "source_id": original["id"],
                        "pool": "train",
                        "view": "gold",
                    }
                )
                labels.append(
                    {
                        "id": sid,
                        "label": original["label"],
                        "history": bool(original["history"]),
                    }
                )
                hashes[sid] = initial_hash
                files[f"data/train/train_environment/{sid}/state.json"] = (
                    root / "train/train_environment" / original["id"] / "state.json"
                ).read_bytes()
            files["gold.jsonl"] = b"".join(encoded(r) for r in rows)
            receipt = write_bundle(
                tasks_path, files, labels, tasks, hashes, {}, "train"
            )
            launch, collected = directory / "launch", directory / "collected"
            launch.mkdir()
            collected.mkdir()
            spec = {"alpha": 1, "inference_transform": "untied-merge-cache-i10"}
            plan = {
                "authorization": "USER-APPROVED v25-D R sampling",
                "job": "invented-test",
                "training": False,
                "hard_wall_seconds": 7200,
                "sampling_total_wall_seconds": 28800,
                "job_index": 0,
                "evaluation_labels_uploaded": False,
                "final_states_uploaded": False,
                "spec": spec,
                "pins": {},
                "task_manifest_sha256": receipt["manifest_sha256"],
            }
            raw = encoded(plan)
            (launch / "plan.local.json").write_bytes(raw)
            atomic_json(
                launch / "cpu-preflight.json",
                {
                    "plan_sha256": digest(raw),
                    "local_scoring_sha256": receipt["scoring_sha256"],
                },
            )
            atomic_json(
                collected / "input-provenance.json",
                {
                    "job": plan["job"],
                    "file_pins": {},
                    "spec": spec,
                    "task_manifest_sha256": receipt["manifest_sha256"],
                    "training": False,
                    "evaluation_labels_uploaded": False,
                    "final_states_uploaded": False,
                    "single_gpu_per_process": True,
                },
            )
            for shard in (0, 1):
                path = collected / f"r-p{shard}"
                path.mkdir()
                sid = rows[shard]["id"]
                for index in range(4 if shard == 0 else 2):
                    calls = original["label"]["tool_calls"] if index in (1, 2) else []
                    state_hash = (
                        (final_hash if index == 1 else "forged")
                        if calls
                        else initial_hash
                    )
                    prediction = {
                        "id": sid,
                        "tool_calls": calls,
                        "state_hash": state_hash,
                    }
                    sample = {
                        "index": index,
                        "seed": rollout_seed(sid, index),
                        **sampling_options(index),
                    }
                    trace = {
                        "id": sid,
                        "timed_out": False,
                        "execution_error": False,
                        "elapsed_seconds": 1,
                        "trace": [{"executed": call} for call in calls],
                        "sampling": sample,
                        "sampling_requested": sample,
                    }
                    (path / f"rollout-{index}.jsonl").write_bytes(encoded(prediction))
                    (path / f"rollout-{index}.traces.jsonl").write_bytes(encoded(trace))
            output = directory / "scored"
            subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve().parents[1] / "scripts/v25_r_score.py"),
                    "--tasks",
                    str(tasks_path),
                    "--launch",
                    str(launch),
                    "--collected",
                    str(collected),
                    "--output",
                    str(output),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            report = json.loads((output / "report.json").read_text())
            self.assertEqual(report["summary"]["fixable"], 1)
            self.assertEqual(report["summary"]["unobserved"], 1)
            outcomes = json.loads((output / "outcomes.json").read_text())
            self.assertEqual(outcomes[rows[0]["id"]]["2"]["reward"], 0)
            self.assertEqual(outcomes[rows[0]["id"]]["2"]["error_type"], "hash_invalid")
            selection = json.loads((output / "selections.json").read_text())[0]
            self.assertEqual(
                (selection["status"], selection["rollout_index"], selection["repeats"]),
                ("fixable", 1, 3),
            )


if __name__ == "__main__":
    unittest.main()
