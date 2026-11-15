import base64
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v22_assets import expand_assets
from v22_jobs import digest
from v22_training import fingerprint, sha
from v24_public_final import final_spec, select_final
from v24_resample import selected_groups
from v24_wave_prepare import final_parent, prepare


class WavePreparationTests(unittest.TestCase):
    def fixture(self, root, *, final=True, optimizer=True, config=None):
        parent = {
            "job": "fixture-parent",
            "config": config
            or {"arm": {"seed": 2026}, "pool_pins": {"GOLD_ALL": "pin"}},
        }
        position = {"epoch": 1, "cursor": 7, "sources_seen": 3007}
        signature = fingerprint(parent["config"]["arm"], parent["config"]["pool_pins"])
        state = {
            **position,
            "fingerprint": signature,
            "attempted_updates": 1600,
            "skips": 0,
        }
        prefix = "fit/checkpoints/c00003007/"

        def write(name, value):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value))

        write("fit/latest.json", {**position, "checkpoint": "c00003007"})
        write(
            prefix + "training.json",
            {
                "state": state,
                "adapter_sha256": {"adapter_model.safetensors": "remote-only-adapter"},
            },
        )
        write(prefix + "input-provenance.json", {"job": parent["job"]})
        write("fit/input-provenance.json", {"job": parent["job"]})
        pins = {
            "training.json": sha(root / prefix / "training.json"),
            "adapter/adapter_model.safetensors": "remote-only-adapter",
        }
        if optimizer:
            pins["optimizer.pt"] = "remote-only-optimizer"
        write(
            prefix + "resume-receipt.json",
            {"fingerprint": signature, "next_position": position, "files_sha256": pins},
        )
        write(
            "fit/evaluation-queue/c00003007.json",
            {"final": final, "sources_seen": 3007},
        )
        files = {str(p.relative_to(root)): sha(p) for p in root.rglob("*.json")}
        write(
            "collection.json",
            {"job": parent["job"], "remote_status": "COMPLETE", "files_sha256": files},
        )
        return parent, state

    def test_final_receipts_preserve_exact_resume_without_local_weights(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent, state = self.fixture(root)
            actual, contract = final_parent(parent, root)
            self.assertEqual(actual, state)
            self.assertEqual(contract["next_position"]["sources_seen"], 3007)
            self.assertFalse(list(root.rglob("*.pt")))
            (root / "fit/latest.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "receipt changed"):
                final_parent(parent, root)

    def test_incomplete_or_wrong_parent_cannot_launch_a_child(self):
        for options in ({"final": False}, {"optimizer": False}):
            with (
                self.subTest(options=options),
                tempfile.TemporaryDirectory() as directory,
            ):
                parent, _ = self.fixture(Path(directory), **options)
                with self.assertRaisesRegex(ValueError, "exact final"):
                    final_parent(parent, directory)
        with tempfile.TemporaryDirectory() as directory:
            parent, _ = self.fixture(Path(directory))
            parent["job"] = "different-parent"
            with self.assertRaisesRegex(ValueError, "terminal parent"):
                final_parent(parent, directory)

    def test_selected_retained_checkpoint_does_not_follow_latest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent, state = self.fixture(root, final=False)
            (root / "fit/latest.json").write_text("{}")
            actual, contract = final_parent(parent, root, "c00003007")
            self.assertEqual(actual, state)
            self.assertEqual(
                contract["next_position"],
                {key: state[key] for key in ("epoch", "cursor", "sources_seen")},
            )
            record = root / "fit/checkpoints/c00003007/training.json"
            record.write_text("{}")
            with self.assertRaisesRegex(ValueError, "receipt changed"):
                final_parent(parent, root, "c00003007")
        with tempfile.TemporaryDirectory() as directory:
            parent, _ = self.fixture(Path(directory), final=False, optimizer=False)
            with self.assertRaisesRegex(ValueError, "optimizer"):
                final_parent(parent, directory, "c00003007")

    def test_cancelled_parent_uses_only_the_last_fully_saved_checkpoint(self):
        for status in ("CANCELLED", "CANCEL_ACKNOWLEDGED"):
            with (
                self.subTest(status=status),
                tempfile.TemporaryDirectory() as directory,
            ):
                root = Path(directory)
                parent, state = self.fixture(root, final=False)
                collection = json.loads((root / "collection.json").read_text())
                collection["remote_status"] = status
                (root / "collection.json").write_text(json.dumps(collection))
                actual, resume = final_parent(parent, root)
                self.assertEqual(actual, state)
                self.assertEqual(resume["next_position"]["sources_seen"], 3007)
                selection = select_final(parent, root)
                self.assertEqual(selection["checkpoint"], "c00003007")
                self.assertIn("Last fully saved", selection["selection_rule"])
                self.assertIn("unsaved training tail", selection["selection_rule"])

                parent["config"]["wave_pilot"] = {"sources": 720}
                with (
                    patch("v24_public_final.collected_wave_pilot", return_value=None),
                    self.assertRaisesRegex(ValueError, "passing pilot"),
                ):
                    select_final(parent, root)
                del parent["config"]["wave_pilot"]

                collection["remote_status"] = "RUNNING"
                (root / "collection.json").write_text(json.dumps(collection))
                with self.assertRaisesRegex(ValueError, "terminal parent"):
                    final_parent(parent, root)
                collection["remote_status"] = status
                (root / "collection.json").write_text(json.dumps(collection))

                (root / "fit/latest.json").write_text("{}")
                with self.assertRaisesRegex(ValueError, "receipt changed"):
                    final_parent(parent, root)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent, _ = self.fixture(root, final=False, optimizer=False)
            collection = json.loads((root / "collection.json").read_text())
            collection["remote_status"] = "CANCELLED"
            (root / "collection.json").write_text(json.dumps(collection))
            with self.assertRaisesRegex(ValueError, "optimizer"):
                final_parent(parent, root)

    def test_public_selects_exact_final_and_checks_its_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent, _ = self.fixture(root)
            parent["config"].update(
                job=parent["job"], evaluation_spec={"controller": {"max_turns": 12}}
            )
            parent["config"]["arm"]["datasets"] = {}
            # Re-pin the recipe after completing this test's inference config.
            parent, _ = self.fixture(root, config=parent["config"])
            selection, spec = final_spec(parent, root, {"model.safetensors": "asr"})
            self.assertEqual(selection["sources_seen"], 3007)
            self.assertEqual(
                spec["checkpoint_record"], "checkpoints/c00003007/training.json"
            )
            self.assertEqual(spec["alpha"], 1)
            self.assertEqual(spec["skipped_steps"], 0)
            self.assertEqual(spec["asr_sha256"], {"model.safetensors": "asr"})
            (root / "fit/checkpoints/c00003007/input-provenance.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "provenance differs"):
                final_spec(parent, root, {"model.safetensors": "asr"})

    def test_resample_keeps_clean_noisy_groups_and_honors_exclusions(self):
        rows = [
            {"id": f"syn-{i}{view}", "parent_id": f"syn-{i}"}
            for i in range(10)
            for view in ("", ":noisy")
        ]
        original = copy.deepcopy(rows)
        chosen = selected_groups(rows, {"syn-3"}, "fixed", 4)
        self.assertEqual(len(chosen), 8)
        self.assertNotIn("syn-3", {r["parent_id"] for r in chosen})
        self.assertEqual(chosen, selected_groups(rows, {"syn-3"}, "fixed", 4))
        self.assertEqual(rows, original)
        for field in ("id", "parent_id"):
            for prefix in ("public_", "private_"):
                contaminated = copy.deepcopy(rows)
                contaminated[0][field] = prefix + "1"
                with self.assertRaisesRegex(ValueError, "Test sources"):
                    selected_groups(contaminated, set(), "fixed", 4)

    def test_wave_public_requires_the_collected_pilot_to_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent, _ = self.fixture(root)
            parent["config"]["wave_pilot"] = {"sources": 720}
            with patch("v24_public_final.collected_wave_pilot") as checked:
                for decision in (None, {"value": "fail"}, {"value": "incomplete"}):
                    checked.return_value = decision
                    with self.assertRaisesRegex(ValueError, "passing pilot"):
                        select_final(parent, root)
                checked.return_value = {"value": "pass"}
                self.assertEqual(select_final(parent, root)["sources_seen"], 3007)

    def test_legacy_f5_child_can_import_the_new_hold_evaluator_in_isolation(self):
        # F4/F5 parents predate SYNTH_HOLD and do not ship its Python module.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            names = ("GOLD_ALL", "NOISY_ALL", "REPLAY_PUBLIC", "REPLAY_MASKED")
            payloads = {
                f"pools/{name}.jsonl": b"".join(
                    (json.dumps({"id": f"train_{name}_{i}"}) + "\n").encode()
                    for i in range(10)
                )
                for name in names
            }
            payloads["scripts/v22_jobs.py"] = (
                Path(__file__).parents[1] / "scripts/v22_jobs.py"
            ).read_bytes()
            config = {
                "arm_name": "F5",
                "excluded_ancestry": [],
                "arm": {
                    "seed": 2026,
                    "datasets": dict.fromkeys(names, "all"),
                    "learning_rate": 5e-5,
                    "gradient_accumulation": 2,
                    "final_all_data": True,
                },
                "pools": {name: f"pools/{name}.jsonl" for name in names},
                "pool_pins": {
                    name: digest(payloads[f"pools/{name}.jsonl"]) for name in names
                },
            }
            collected = root / "collected"
            parent, _ = self.fixture(collected, config=config)
            parent.update(
                finish_by="2026-11-14T18:00:00+07:00",
                files={
                    name: base64.b64encode(raw).decode()
                    for name, raw in payloads.items()
                },
                pins={name: digest(raw) for name, raw in payloads.items()},
            )
            plan_path = root / "parent.json"
            plan_path.write_text(json.dumps(parent))
            bus = root / "outputs/handoff/v22"
            bus.mkdir(parents=True)
            hold = root / "fixed-hold.jsonl"
            hold.write_text("{}\n")
            (bus / "datasets.json").write_text(
                json.dumps(
                    {
                        "synth_batches": [
                            {
                                "hold": hold.name,
                                "files_sha256": {hold.name: sha(hold)},
                            }
                        ]
                    }
                )
            )
            shared, output = root / "assets", root / "fixture-child"
            with patch(
                "v24_wave_prepare.accepted_hold_assets",
                return_value={"synth-hold/manifest.json": b"{}\n"},
            ):
                prepare(
                    root,
                    plan_path,
                    collected,
                    shared,
                    output,
                    "F5-c",
                    sources=720,
                    finish_by="2026-11-15T04:00:00+07:00",
                )
                prepare(
                    root,
                    plan_path,
                    collected,
                    shared,
                    root / "no-deadline",
                    "F5-c",
                    sources=720,
                )
                w2b = root / "fixture-w2b"
                prepare(
                    root,
                    plan_path,
                    collected,
                    shared,
                    w2b,
                    "W2b-top-seed2",
                    sources=720,
                    wave="W2b",
                    checkpoint="c00003007",
                    seed=2027,
                    hours=10.5,
                    hypothesis="A second shuffle may improve the same-line soup.",
                    finish_by="2026-11-15T23:00:00+07:00",
                )
                with self.assertRaisesRegex(ValueError, "name its public-selected"):
                    prepare(
                        root,
                        plan_path,
                        collected,
                        shared,
                        root / "missing-choice",
                        "W2b-top",
                        wave="W2b",
                    )
                with self.assertRaisesRegex(ValueError, "select the final"):
                    prepare(
                        root,
                        plan_path,
                        collected,
                        shared,
                        root / "wrong-choice",
                        "F5-c",
                        checkpoint="c00003007",
                    )
                hard_resample = root / "hard-resample"
                hard_resample.mkdir()
                (hard_resample / "report.json").write_text(
                    json.dumps({"hard_examples": {"rows": 1}})
                )
                with self.assertRaisesRegex(ValueError, "reserved for W2b"):
                    prepare(
                        root,
                        plan_path,
                        collected,
                        shared,
                        root / "wrong-wave",
                        "F5-S50",
                        resample=hard_resample,
                    )
            sealed = json.loads((w2b / "plan.local.json").read_text())
            self.assertEqual(sealed["hard_wall_seconds"], 37800)
            self.assertEqual(sealed["finish_by"], "2026-11-15T23:00:00+07:00")
            self.assertEqual(sealed["config"]["arm"]["seed"], 2027)
            self.assertEqual(sealed["resume"]["next_position"]["sources_seen"], 3007)
            self.assertEqual(sealed["authorization"], "USER-APPROVED v25-A W2b")
            self.assertNotIn(
                "finish_by",
                json.loads((root / "no-deadline/plan.local.json").read_text()),
            )
            child = expand_assets(
                json.loads((output / "plan.local.json").read_text()), shared
            )
            self.assertEqual(child["finish_by"], "2026-11-15T04:00:00+07:00")
            staged = root / "isolated-code"
            staged.mkdir()
            for name, encoded in child["files"].items():
                if name.startswith("scripts/"):
                    (staged / Path(name).name).write_bytes(base64.b64decode(encoded))
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    (
                        "import sys; sys.path.insert(0, sys.argv[1]); "
                        "from v23_synth_hold import evaluation_inputs; "
                        "assert callable(evaluation_inputs)"
                    ),
                    str(staged),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
