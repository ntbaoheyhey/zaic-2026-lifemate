import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_training import fingerprint, sha
from v25_public import public_spec, validate_plan
from v25_public_checkpoint import select_checkpoint


class PublicCheckpointTests(unittest.TestCase):
    def fixture(self, root, arm="KB", cards_on=True):
        launch, collected = root / "launch", root / "collected"
        launch.mkdir()
        collected.mkdir()
        cards = {"path": "cards.json", "sha256": "c" * 64}
        option = cards if cards_on else None
        job, checkpoint = "v25d-test-final", "c00004370"
        original = {
            "controller": {"controller": "native", "timeout": 50},
            "alpha": 1.0,
            "base_sha256": {"model.safetensors": "base"},
            "asr_sha256": {"model.safetensors": "asr"},
            "inference_transform": "untied-merge-cache-i10",
        }
        config = {
            "arm_name": arm,
            "arm": {"source_budget": 4370, "datasets": {"GOLD_ALL": 2}},
            "pool_pins": {"GOLD_ALL": "pool"},
            "evaluation_spec": copy.deepcopy(original),
            "job": job,
        }
        plan = {
            "job": job,
            "authorization": "USER-APPROVED v25-D " + arm,
            "training": True,
            "config": config,
            "pins": {"source": "pin"},
            "tool_cards": option,
            "segment_kind": "final",
        }

        def write(path, value):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value))

        write(launch / "plan.local.json", plan)
        pin = sha(launch / "plan.local.json")
        write(launch / "cpu-preflight.json", {"plan_sha256": pin, "passed": True})
        claim = {
            "job": job,
            "session": "V25D",
            "status": "done",
            "kernel_slug": "owner/zaic26-v25d-test-final",
            "notebook_version": 1,
        }
        write(root / "outputs/handoff/kaggle-claims.json", {"claims": [claim]})
        position = {"epoch": 1, "cursor": 226, "sources_seen": 4370}
        latest = {"checkpoint": checkpoint, **position}
        for name in ("latest.json", "training-finished.json"):
            write(collected / "fit" / name, latest)
        state = {
            **position,
            "fingerprint": fingerprint(config["arm"], config["pool_pins"]),
            "nonfinite_loss": False,
        }
        folder = collected / "fit/checkpoints" / checkpoint
        record = {"state": state, "adapter_sha256": {"adapter_model.safetensors": "a"}}
        provenance = {
            "job": job,
            "arm": config["arm"],
            "pool_pins": config["pool_pins"],
            "file_pins": plan["pins"],
            "tool_cards": option,
            "base_pins": original["base_sha256"],
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
        }
        write(folder / "training.json", record)
        for p in (
            folder / "input-provenance.json",
            collected / "fit/input-provenance.json",
        ):
            write(p, provenance)
        write(
            folder / "resume-receipt.json",
            {
                "fingerprint": state["fingerprint"],
                "next_position": position,
                "files_sha256": {
                    "optimizer.pt": "o",
                    "adapter/adapter_model.safetensors": "a",
                    **{
                        n: sha(folder / n)
                        for n in ("training.json", "input-provenance.json")
                    },
                },
            },
        )
        write(collected / "fit/segment-from-2880.json", {"state": state})
        collection = {
            **{k: claim[k] for k in ("job", "kernel_slug", "notebook_version")},
            "remote_status": "COMPLETE",
            "weights_downloaded": False,
            "files_sha256": {
                p.relative_to(collected).as_posix(): sha(p)
                for p in collected.rglob("*")
                if p.is_file()
            },
        }
        write(collected / "collection.json", collection)
        score = {
            "job": job,
            "arm": arm,
            "checkpoint": checkpoint,
            "sources_seen": 4370,
            "plan_sha256": pin,
            "cards_sha256": option["sha256"] if option else None,
            "verdict": {"status": "NO_COLLAPSE_ALARM", "public_gate": False}
            if arm == "KB"
            else {"status": "FINAL_MEASURED", "pilot_passed": True},
        }
        measurement = root / "measurement.json"
        write(measurement, score)
        return (root, launch, collected, measurement, original, cards), write

    def test_kb_final_remains_a_measurement_when_its_slot_gate_fails(self):
        with tempfile.TemporaryDirectory() as d:
            args, _ = self.fixture(Path(d))
            selected = select_checkpoint(*args)
            self.assertEqual(
                selected["evidence"]["selection_rule"], "Exact final checkpoint"
            )
            self.assertFalse(selected["evidence"]["slot_eligible"])
            self.assertFalse(selected["evidence"]["weights_downloaded"])
            self.assertEqual(
                selected["spec"]["adapter_sha256"], {"adapter_model.safetensors": "a"}
            )
            self.assertEqual(
                selected["source"]["receipt_path"],
                "fit/checkpoints/c00004370/resume-receipt.json",
            )

    def test_tampered_collection_or_measurement_cannot_select_weights(self):
        for fault in ("latest", "measurement", "claim"):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as d:
                args, write = self.fixture(Path(d))
                root, _, collected, measurement, *_ = args
                if fault == "latest":
                    write(collected / "fit/latest.json", {"checkpoint": "c00002880"})
                elif fault == "measurement":
                    score = json.loads(measurement.read_text())
                    write(measurement, {**score, "checkpoint": "c00002880"})
                else:
                    p = root / "outputs/handoff/kaggle-claims.json"
                    claims = json.loads(p.read_text())
                    claims["claims"][0]["session"] = "V23A"
                    write(p, claims)
                with self.assertRaises(ValueError):
                    select_checkpoint(*args)

    def test_k1_requires_its_passed_pilot_and_original_controller(self):
        with tempfile.TemporaryDirectory() as d:
            args, write = self.fixture(Path(d), "K1")
            self.assertEqual(select_checkpoint(*args)["arm"], "K1")
            score = json.loads(args[3].read_text())
            write(
                args[3],
                {
                    **score,
                    "verdict": {"status": "FINAL_MEASURED", "pilot_passed": False},
                },
            )
            with self.assertRaisesRegex(ValueError, "passing pilot"):
                select_checkpoint(*args)
            write(args[3], score)
            args[4]["controller"]["max_tokens"] = 999
            with self.assertRaisesRegex(ValueError, "inference contract"):
                select_checkpoint(*args)

    def test_r1_no_cards_keeps_the_same_public_worker_and_contract(self):
        with tempfile.TemporaryDirectory() as d:
            args, _ = self.fixture(Path(d), "R1", False)
            selected = select_checkpoint(*args)
            spec = public_spec(selected["spec"], args[4]["asr_sha256"], None)
            self.assertNotIn("tool_cards", spec["controller"])
            plan = {
                "authorization": "USER-APPROVED v25-D R1 public",
                "public_arm": "R1",
                "training": False,
                "hard_wall_seconds": 11520,
                "evaluation_labels_uploaded": False,
                "final_states_uploaded": False,
                "shards": [0, 1],
                "samples": 634,
                "tool_cards": None,
                "pins": {},
                "config": {"evaluation_spec": spec},
                "resume": {"parent_job": selected["source"]["job"]},
            }
            validate_plan(plan)
            with self.assertRaises(ValueError):
                validate_plan({**plan, "resume": {"parent_job": "different"}})


if __name__ == "__main__":
    unittest.main()
