import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import test_asr_trajectories
from audit_asr_trajectories import audit_exports, verify_provenance, verify_report
from build_asr_trajectories import augment
from build_trajectories import step_examples
from test_trajectories import Tokenizer
from transcribe_training import digest


class ASRTrainingAuditTests(unittest.TestCase):
    def fixture(self, directory, *, lost=False):
        row, catalog, trajectory, transcripts = (
            test_asr_trajectories.ASRTrajectoryTests().fixture()
        )
        prepared = {"partitions": {"train": [row["id"]], "train-heldout": []}}
        if lost:
            transcripts["current.wav"] = "slot missing"
        variant, detail = augment(trajectory, row, catalog, transcripts)
        examples = []
        if variant is not None:
            examples = list(step_examples(variant, catalog, "native", Tokenizer()))
            for example in examples:
                example.update(id=example["id"] + ":asr", input_mode="asr")
        (directory / "train.jsonl").write_text(
            "".join(json.dumps(e) + "\n" for e in examples)
        )
        (directory / "train-heldout.jsonl").write_text("")
        (directory / "filter-details.jsonl").write_text(json.dumps(detail) + "\n")
        return (
            [row],
            [trajectory],
            prepared,
            catalog,
            transcripts,
            Tokenizer(),
            directory,
            "native",
        )

    def test_verified_gold_observations_asr_input_and_tokens_reconstruct(self):
        with tempfile.TemporaryDirectory() as folder:
            args = self.fixture(Path(folder))
            result = audit_exports(*args)
            self.assertTrue(result["passed"])
            self.assertEqual(result["examples_verified"], 3)
            self.assertEqual(result["counts"]["train_kept"], 1)
            verify_report(result, copy.deepcopy(result))
            for key in ("counts", "groups", "tokens"):
                changed = copy.deepcopy(result)
                changed[key] = {}
                with (
                    self.subTest(key=key),
                    self.assertRaisesRegex(ValueError, "aggregate"),
                ):
                    verify_report(result, changed)

    def test_missing_required_checkpoint_binding_and_changed_files_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            checkpoint = Path(folder) / "checkpoint.json"
            replay = Path(folder) / "replay.jsonl"
            checkpoint.write_text("asr fixture")
            replay.write_text("audited replay")
            paths = [checkpoint, replay]
            recorded = {str(p): digest(p) for p in paths}
            verify_provenance(recorded, paths)
            with self.assertRaisesRegex(ValueError, "missing or changed"):
                verify_provenance({str(replay): digest(replay)}, paths)
            checkpoint.write_text("a different complete checkpoint")
            with self.assertRaisesRegex(ValueError, "missing or changed"):
                verify_provenance(recorded, paths)

    def test_injected_gold_future_target_and_mask_drift_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            args = self.fixture(directory)
            path = directory / "train.jsonl"
            examples = [json.loads(line) for line in path.read_text().splitlines()]
            for field in (
                "prompt",
                "completion",
                "label",
                "final_state",
                "prompt_tokens",
            ):
                changed = copy.deepcopy(examples)
                changed[0][field] = "GOLD_OR_HIDDEN_INJECTION"
                path.write_text("".join(json.dumps(e) + "\n" for e in changed))
                with (
                    self.subTest(field=field),
                    self.assertRaisesRegex(ValueError, "causal"),
                ):
                    audit_exports(*args)

    def test_dropped_slot_cannot_be_reintroduced_and_filter_cannot_be_rewritten(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            args = self.fixture(directory, lost=True)
            result = audit_exports(*args)
            self.assertEqual(result["examples_verified"], 0)
            self.assertEqual(result["counts"]["train_dropped"], 1)
            path = directory / "train.jsonl"
            path.write_text('{"id":"injected"}\n')
            with self.assertRaisesRegex(ValueError, "extra"):
                audit_exports(*args)
            path.write_text("")
            path = directory / "filter-details.jsonl"
            detail = json.loads(path.read_text())
            detail["eligible"] = True
            path.write_text(json.dumps(detail) + "\n")
            with self.assertRaisesRegex(ValueError, "Filter"):
                audit_exports(*args)


if __name__ == "__main__":
    unittest.main()
