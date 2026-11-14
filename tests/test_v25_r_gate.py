import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_training import sha
from v25_r_gate import combine, markdown, verify_pool
from v25_r_score import select_task, summarize
from v25_sampling import rollout_seed


def pool(kind, count):
    tasks = [
        {
            "id": f"{kind}_fixture_{i}",
            "source_id": f"{kind}_source_{i}",
            "pool": kind,
            "view": "gold",
        }
        for i in range(count)
    ]
    outcomes = {
        t["id"]: {
            str(i): {
                "reward": reward,
                "trajectory_bytes": 100 - i,
                "calls": 2,
                "seed": rollout_seed(t["id"], i),
            }
            for i, reward in enumerate([0, 1, 1, 0])
        }
        for t in tasks
    }
    summary = summarize(tasks, outcomes)
    return {
        "pool": kind,
        "tasks": tasks,
        "outcomes": outcomes,
        "selections": [select_task(t, outcomes[t["id"]]) for t in tasks],
        "report": {
            "pool": kind,
            "summary": summary,
            "groups": {"view:gold": summary},
            "greedy_error_types": {"wrong_arguments_or_state": count},
        },
        "pins": {},
    }


class RewardGateTests(unittest.TestCase):
    def test_threshold_is_measured_tasks_and_fail_emits_no_training_selection(self):
        report, selected = combine([pool("train", 150), pool("synth", 149)])
        self.assertEqual(report["verdict"], "fail")
        self.assertEqual(selected, [])
        report, selected = combine([pool("train", 150), pool("synth", 150)])
        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(report["weighted_rft_rows"], 900)
        self.assertEqual(len(selected), 300)
        self.assertIn("**PASS**", markdown(report))

    def test_shortest_rewarded_sample_and_gold_weights(self):
        p = pool("train", 1)
        task = p["tasks"][0]
        group = p["outcomes"][task["id"]]
        self.assertEqual(select_task(task, group)["rollout_index"], 2)
        self.assertEqual(select_task(task, group)["repeats"], 3)
        group["1"]["trajectory_bytes"] = group["2"]["trajectory_bytes"]
        group["1"]["calls"] = 1
        self.assertEqual(select_task(task, group)["rollout_index"], 1)
        for row in group.values():
            row["reward"] = 0
        selected = select_task(task, group)
        self.assertTrue(selected["gold"])
        self.assertEqual(selected["repeats"], 2)

    def test_solved_and_incomplete_tasks_cannot_enter_the_training_selection(self):
        p = pool("train", 1)
        task = p["tasks"][0]
        group = p["outcomes"][task["id"]]
        group["0"]["reward"] = 1
        self.assertNotIn("repeats", select_task(task, group))
        group["0"]["reward"] = 0
        del group["3"]
        result = select_task(task, group)
        self.assertEqual(result["status"], "unobserved")
        self.assertNotIn("repeats", result)

    def test_duplicate_pools_tasks_or_source_ancestry_are_rejected(self):
        for pools in ([pool("train", 150)], [pool("train", 150), pool("train", 150)]):
            with self.assertRaises(ValueError):
                combine(pools)
        for key in ("id", "source_id"):
            first, second = pool("train", 1), pool("synth", 1)
            second["tasks"][0][key] = first["tasks"][0][key]
            with self.assertRaisesRegex(ValueError, "overlap"):
                combine([first, second])

    def test_verification_rejects_modified_evidence_and_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tasks, scores = root / "tasks", root / "scores"
            (tasks / "bundle").mkdir(parents=True)
            scores.mkdir()
            p = pool("train", 1)

            def write(path, value):
                path.write_text(json.dumps(value))

            manifest = {
                "kind": "train",
                "tasks": p["tasks"],
                "ids": [t["id"] for t in p["tasks"]],
            }
            write(tasks / "bundle/manifest.json", manifest)
            write(tasks / "scoring.local.jsonl", {})
            artifact = root / "predictions.jsonl"
            artifact.write_text("fixture")
            receipt = {
                "kind": "train",
                "manifest_sha256": sha(tasks / "bundle/manifest.json"),
                "scoring_sha256": sha(tasks / "scoring.local.jsonl"),
            }
            write(tasks / "receipt.json", receipt)
            report = {
                **p["report"],
                "score_on": "Mac CPU",
                "task_manifest_sha256": receipt["manifest_sha256"],
                "local_scoring_sha256": receipt["scoring_sha256"],
                "artifacts_sha256": {str(artifact): sha(artifact)},
            }
            write(scores / "report.json", report)
            write(scores / "outcomes.json", p["outcomes"])
            write(scores / "selections.json", p["selections"])
            verified = verify_pool(tasks, scores)
            self.assertEqual(verified["report"]["summary"]["fixable"], 1)
            changed = copy.deepcopy(p["selections"])
            changed[0]["rollout_index"] = 1
            write(scores / "selections.json", changed)
            with self.assertRaisesRegex(ValueError, "selections"):
                verify_pool(tasks, scores)
            write(scores / "selections.json", p["selections"])
            artifact.write_text("changed")
            with self.assertRaisesRegex(ValueError, "artifact"):
                verify_pool(tasks, scores)


if __name__ == "__main__":
    unittest.main()
