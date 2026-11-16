import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_training import audit_exports, overlap_audit, verify_example
from build_trajectories import replay, step_examples
from test_trajectories import Environment, Tokenizer, fixture


class TrainingAuditTests(unittest.TestCase):
    def test_exact_and_near_duplicates_include_short_texts_and_all_heldout(self):
        original = {
            "dataset_sha256": "hash",
            "partitions": {
                "train": ["t1", "t2", "t3"],
                "dev": ["a", "b"],
                "validation": ["v"],
            },
        }
        dev_ab = {
            "dataset_sha256": "hash",
            "partitions": {"dev-A": ["a"], "dev-B": ["b"]},
        }
        texts = {
            "t1": "Xin chào!",
            "a": "xin chào",
            "t2": " ".join(str(i) for i in range(30)),
            "b": " ".join(str(i) for i in range(31)),
            "t3": "Nội dung riêng",
            "v": "nội dung riêng",
        }
        metadata = [{"id": sid, "audio_text": text} for sid, text in texts.items()]
        report = overlap_audit(metadata, ["t1", "t2", "t3"], original, dev_ab)
        self.assertFalse(report["passed"])
        self.assertEqual(report["matches"], 3)
        self.assertEqual(
            report["matches_by_partition"], {"dev-A": 1, "dev-B": 1, "validation": 1}
        )
        with self.assertRaisesRegex(ValueError, "original train"):
            overlap_audit(metadata, ["v"], original, dev_ab)
        with self.assertRaisesRegex(ValueError, "original train"):
            overlap_audit(metadata, ["t1", "t1"], original, dev_ab)
        metadata[0]["audio_text"] = "Completely independent request"
        self.assertTrue(overlap_audit(metadata, ["t1"], original, dev_ab)["passed"])

    def test_rejects_future_label_state_and_extra_metadata_in_export(self):
        expected = {"prompt": "safe", "completion": "current target"}
        for field in ("prompt", "completion", "label", "final_state"):
            actual = {**expected, field: "HIDDEN_OR_FUTURE_SENTINEL"}
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "causal"),
            ):
                verify_example(actual, expected)

    def prepare_exports(self, directory):
        row, catalog = fixture()
        prepared = {"partitions": {"train": [row["id"]], "train-heldout": []}}
        trajectory = replay(row, catalog, lambda _: Environment())
        (directory / "replay.jsonl").write_text(json.dumps(trajectory) + "\n")
        for controller in ("baseline", "native"):
            examples = list(step_examples(trajectory, catalog, controller, Tokenizer()))
            (directory / f"{controller}-train.jsonl").write_text(
                "".join(json.dumps(example) + "\n" for example in examples)
            )
            (directory / f"{controller}-train-heldout.jsonl").write_text("")
        return row, catalog, prepared

    def test_reconstructs_actual_results_once_per_source_and_detects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            row, catalog, prepared = self.prepare_exports(directory)
            envs = []

            def factory(sid):
                env = Environment()
                envs.append(env)
                return env

            args = ([row], prepared, catalog, factory, Tokenizer(), directory)
            report = audit_exports(*args)
            self.assertTrue(report["passed"])
            self.assertEqual(report["examples_verified"], 6)
            self.assertEqual(len(envs), 1)
            self.assertEqual(report["counts"]["replayed_calls"], 2)
            path = directory / "replay.jsonl"
            original = path.read_text()
            tampered = json.loads(original)
            tampered["steps"][0]["result"]["state"] = "LEAK"
            path.write_text(json.dumps(tampered) + "\n")
            with self.assertRaisesRegex(ValueError, "observations"):
                audit_exports(*args)
            path.write_text(original)
            path = directory / "native-train.jsonl"
            examples = [json.loads(line) for line in path.read_text().splitlines()]
            for change in ("inject", "missing", "extra", "reorder"):
                changed = copy.deepcopy(examples)
                if change == "inject":
                    changed[0]["prompt"] += "FINAL_SECRET_SENTINEL"
                elif change == "missing":
                    changed.pop()
                elif change == "extra":
                    changed.append(changed[-1])
                else:
                    changed.reverse()
                path.write_text("".join(json.dumps(e) + "\n" for e in changed))
                with self.subTest(change=change), self.assertRaises(ValueError):
                    audit_exports(*args)


if __name__ == "__main__":
    unittest.main()
