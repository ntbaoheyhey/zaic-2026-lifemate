import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from v20_g1_evaluate import G1AudioSample, inference_stack, sha
from v208_public import (
    fit_receipt,
    prepare_input,
    prepare_reference,
    require_reference,
    run,
)
from v2010_f1 import score as score_f1


class G1PublicTests(unittest.TestCase):
    def test_f1_audio_gate_reaches_public_without_claiming_h150_or_g1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, spec_path, _, _, plan_path, old_quality = self.fixture(root)
            spec = json.loads(spec_path.read_text())
            spec.update(
                job="v20-f1-b-01",
                adapter_directory="epoch-006/fit/adapter",
                checkpoint_record="epoch-006/fit/training.json",
                adapter_sha256={
                    "adapter_config.json": "config",
                    "adapter_model.safetensors": "weight",
                },
            )
            spec_path.write_text(json.dumps(spec))
            fit = {
                "status": "PASS",
                "parent_job": "v20-f1-b-01",
                "epoch": 6,
                "checkpoint_adapter_sha256": spec["adapter_sha256"],
                "inference_transform": "untied-merge-cache-i10",
                "teacher_forced": {
                    "complete_sources": True,
                    "exact_action_percent": 95,
                },
                "panels": {"train100": {"complete": True, "score": 85}},
            }
            fit_path = root / "fit.json"
            fit_path.write_text(json.dumps(fit))
            plan = json.loads(plan_path.read_text())
            plan.update(
                audio_only=True,
                authorization="USER-APPROVED v20.10",
                training=False,
                evaluation_labels_uploaded=False,
                final_states_uploaded=False,
                parent_job="v20-f1-b-01",
                panels={"A152": 152},
                hard_wall_seconds=7200,
                fit_verdict_sha256=sha(fit_path),
            )
            plan["files"]["spec.json"] = base64.b64encode(
                spec_path.read_bytes()
            ).decode()
            plan_path.write_text(json.dumps(plan))
            collected = spec_path.parent
            provenance_path = collected / "input-provenance.json"
            provenance = json.loads(provenance_path.read_text())
            provenance.update(
                parent_job=plan["parent_job"],
                plan_sha256=sha(plan_path),
                spec_sha256=sha(spec_path),
            )
            provenance_path.write_text(json.dumps(provenance))
            run_path = collected / "A152.run.json"
            run_info = json.loads(run_path.read_text())
            run_info.update(spec_sha256=sha(spec_path), fit_receipt=fit_receipt(spec))
            run_path.write_text(json.dumps(run_info))
            (collected / "H150.run.json").unlink()
            (collected / "collection.json").write_text(
                json.dumps(
                    {
                        "job": plan["job"],
                        "gpu_hours_actual": 0.1,
                    }
                )
            )
            (collected / "wall-result.json").write_text(
                json.dumps(
                    {
                        "elapsed_seconds": 350,
                        "hard_budget_seconds": 7200,
                    }
                )
            )
            quality = json.loads(old_quality.read_text())
            quality["panels"].pop("H150")
            quality.update(spec_sha256=sha(spec_path))
            verdict = root / "f1-verdict"
            with patch("v2010_f1.measure_panels", return_value=quality) as measure:
                result = score_f1(plan_path, collected, root, root, fit_path, verdict)
            self.assertEqual(measure.call_args.args[-1], ("A152",))
            self.assertEqual(result["status"], "F1_AUDIO_PASS")
            self.assertFalse(result["g1_pass"])
            reference_path = root / "f1-reference.json"
            reference = prepare_reference(
                plan_path, collected, verdict / "report.json", repo, reference_path
            )
            self.assertEqual(set(reference["quality"]["panels"]), {"A152"})
            self.assertEqual(require_reference(reference, spec_path, repo), spec)
            self.assertFalse(reference["quality"]["g3_recipe_eligible"])
            with self.assertRaisesRegex(ValueError, "overwrite"):
                score_f1(plan_path, collected, root, root, fit_path, verdict)
            for key, value in (
                ("score", 34.393462),
                ("execution_errors", 1),
                ("complete", False),
            ):
                changed = copy.deepcopy(reference)
                changed["quality"]["panels"]["A152"][key] = value
                with self.subTest(key=key), self.assertRaises(ValueError):
                    require_reference(changed, spec_path, repo)
            for section, key, value in (
                ("fit_support", "epoch", 5),
                ("quality", "g1_pass", True),
            ):
                changed = copy.deepcopy(reference)
                changed[section][key] = value
                with self.subTest(key=key), self.assertRaises(ValueError):
                    require_reference(changed, spec_path, repo)

    def fixture(self, root):
        repo = root / "repo"
        (repo / "scripts").mkdir(parents=True)
        source = repo / "scripts/v20_g1_evaluate.py"
        source.write_text("# synthetic measured source\n")
        collected = root / "collected"
        collected.mkdir()
        spec = {
            "alpha": 1.0,
            "controller": {"fewshot_token_budget": 0},
            "inference_transform": "untied-merge-cache-i10",
            "asr_sha256": {},
        }
        spec_path = collected / "g1-spec.json"
        spec_path.write_text(json.dumps(spec))
        plan = {
            "job": "synthetic-eval",
            "parent_job": "synthetic-fit",
            "pins": {"scripts/v20_g1_evaluate.py": sha(source)},
            "files": {"spec.json": base64.b64encode(spec_path.read_bytes()).decode()},
            "model": {},
            "packages": {},
            "template_sha256": "template",
        }
        plan_path = root / "plan.json"
        plan_path.write_text(json.dumps(plan))
        provenance = {
            "job": plan["job"],
            "parent_job": plan["parent_job"],
            "plan_sha256": sha(plan_path),
            "file_pins": plan["pins"],
            "spec_sha256": sha(spec_path),
            "training": False,
            "evaluation_labels_uploaded": False,
            "final_states_uploaded": False,
        }
        (collected / "input-provenance.json").write_text(json.dumps(provenance))
        for name, mode, count in (("H150", "gold", 150), ("A152", "audio", 152)):
            (collected / (name + ".run.json")).write_text(
                json.dumps(
                    {
                        "status": "complete",
                        "panel": name,
                        "mode": mode,
                        "samples": count,
                        "spec_sha256": sha(spec_path),
                        "fit_receipt": fit_receipt(spec),
                        "stack": inference_stack(spec),
                    }
                )
            )
        quality = {
            "status": "PASS",
            "public_candidate": True,
            "alpha": 1.0,
            "spec_sha256": sha(spec_path),
            "panels": {
                name: {
                    "complete": True,
                    "score": score,
                    "execution_errors": 0,
                    "timeouts": 1,
                    "details": [{"private_fixture_label": "omit"}],
                }
                for name, score in (("H150", 60), ("A152", 34.393463))
            },
        }
        quality_path = root / "quality.json"
        quality_path.write_text(json.dumps(quality))
        reference_path = root / "reference.json"
        ref = prepare_reference(
            plan_path, collected, quality_path, repo, reference_path
        )
        return repo, spec_path, reference_path, ref, plan_path, quality_path

    def test_reference_preserves_gates_and_omits_per_sample_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, spec, path, ref, _, _ = self.fixture(Path(tmp))
            self.assertNotIn("private_fixture_label", path.read_text())
            for hscore, expected in ((50, "FALLBACK_PUBLIC"), (60, "PASS")):
                candidate = copy.deepcopy(ref)
                candidate["quality"]["panels"]["H150"]["score"] = hscore
                candidate["quality"]["status"] = expected
                self.assertEqual(require_reference(candidate, spec, repo)["alpha"], 1)
            for panel, key, value in (
                ("H150", "score", 49.999),
                ("A152", "score", 34.393462),
                ("H150", "score", float("nan")),
                ("A152", "execution_errors", 1),
                ("H150", "complete", False),
            ):
                candidate = copy.deepcopy(ref)
                candidate["quality"]["panels"][panel][key] = value
                with (
                    self.subTest(panel=panel, key=key, value=value),
                    self.assertRaises(ValueError),
                ):
                    require_reference(candidate, spec, repo)

    def test_changed_alpha_source_or_partial_sidecar_cannot_authorize_public(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, spec, _, ref, plan, quality = self.fixture(root)
            source = repo / "scripts/v20_g1_evaluate.py"
            source.write_text("# changed runtime\n")
            with self.assertRaisesRegex(ValueError, "changed"):
                require_reference(ref, spec, repo)
            source.write_text("# synthetic measured source\n")
            original = spec.read_bytes()
            changed = json.loads(original)
            changed["alpha"] = 0.75
            spec.write_text(json.dumps(changed))
            with self.assertRaises(ValueError):
                require_reference(ref, spec, repo)
            spec.write_bytes(original)
            path = spec.parent / "H150.run.json"
            partial = json.loads(path.read_text())
            partial["samples"] = 50
            path.write_text(json.dumps(partial))
            with self.assertRaisesRegex(ValueError, "sidecars"):
                prepare_reference(plan, spec.parent, quality, repo, root / "other.json")

    def test_failed_gate_precedes_every_public_input_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, spec, reference, ref, _, _ = self.fixture(root)
            ref["quality"]["panels"]["H150"]["score"] = 0
            reference.write_text(json.dumps(ref))
            with patch("kaggle_public_shards.prepare_shard") as stage:
                with self.assertRaises(ValueError):
                    prepare_input(
                        root / "missing", reference, spec, repo, root / "out", 0
                    )
                stage.assert_not_called()
            self.assertFalse((root / "out").exists())

    def test_ordinal_input_and_runtime_reuse_exact_audio_factory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, spec, reference, _, _, _ = self.fixture(root)
            data = root / "data/public_test"
            (data / "audio").mkdir(parents=True)
            (data / "audio/a.wav").write_bytes(b"synthetic audio")
            (data / "zaic_tools").mkdir()
            (data / "zaic_tools/__init__.py").write_text("# fixture\n")
            (data / "public_test_tools_catalog.json").write_text('{"apps":[]}')
            (data / "sample_submission.jsonl").write_text("{}\n")
            rows = [
                {"id": f"public_{n:04}", "audio": "audio/a.wav", "history": []}
                for n in range(634)
            ]
            for row in rows:
                state = data / "public_test_environment" / row["id"]
                state.mkdir(parents=True)
                (state / "state.json").write_text("{}")
            (data / "public_test.jsonl").write_text(
                "".join(json.dumps(row) + "\n" for row in rows)
            )
            runtime = SimpleNamespace(
                ToolEnv=lambda *a, **kw: SimpleNamespace(
                    get_state_hash=lambda: "fixture-initial"
                )
            )
            bundle = root / "bundle"
            with patch("v208_public.load_runtime", return_value=runtime):
                manifest = prepare_input(
                    root / "data", reference, spec, repo, bundle, 1
                )
            selected = [
                json.loads(line)
                for line in (bundle / "data/public_test/public_test.jsonl")
                .read_text()
                .splitlines()
            ]
            self.assertEqual(selected, rows[317:])
            self.assertFalse(manifest["training_eligible"])
            calls = []

            class Watchdog:
                def __init__(self, factory, settings, startup):
                    self.load_seconds = [0]
                    calls.append((factory, settings, startup))

            asr = root / "asr"
            asr.mkdir()
            # Existing checkpoint/ASR verification has independent tensor fixtures.
            original_verify = __import__("v208_public").verify_files

            def verify(directory, pins, **kwargs):
                if Path(directory) != asr:
                    original_verify(directory, pins, **kwargs)

            with (
                patch("v208_public.verify_fit_checkpoint"),
                patch("v208_public.verify_files", side_effect=verify),
                patch("v208_public.HardWatchdog", Watchdog),
                patch("v208_public.run_guarded_samples") as guarded,
            ):
                run(
                    bundle,
                    reference,
                    spec,
                    repo,
                    root / "training",
                    root / "base",
                    asr,
                    root / "predictions.jsonl",
                )
            self.assertIs(calls[0][0], G1AudioSample)
            self.assertEqual(calls[0][1]["split"], "public_test")
            self.assertEqual(calls[0][1]["fit_spec"], json.loads(spec.read_text()))
            self.assertEqual(calls[0][1]["config"]["fewshot_token_budget"], 0)
            self.assertEqual(calls[0][1]["cuda_dtype"], "float16")
            self.assertIsNone(calls[0][1]["fewshot"])
            self.assertEqual(guarded.call_args.args[0], selected)
            with self.assertRaisesRegex(ValueError, "repeat"):
                run(
                    bundle,
                    reference,
                    spec,
                    repo,
                    "training",
                    "base",
                    asr,
                    root / "predictions.jsonl",
                )
