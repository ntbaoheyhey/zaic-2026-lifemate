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


class G1PublicTests(unittest.TestCase):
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
