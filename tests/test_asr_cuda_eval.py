import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from asr_cuda_eval import (
    audio_requests,
    digest,
    equivalent_base_manifest,
    paired_filter,
    transcribe_request,
    verified_adapter,
    verified_requests,
)


class CudaASREvaluationTests(unittest.TestCase):
    def test_pair_requires_same_gpu_and_strict_name_recall_improvement(self):
        identity = {
            k: "same"
            for k in (
                "input_manifest_sha256",
                "ids",
                "partition",
                "base",
                "gpu",
                "dtype",
                "torch",
                "packages",
                "source_sha256",
                "backend_sha256",
                "settings",
            )
        }
        identity.update(adapter=None, smoke=False)
        control_run = {"identity": identity, "status": "complete"}
        candidate_run = copy.deepcopy(control_run)
        candidate_run["identity"]["adapter"] = {"weights": "candidate"}
        control = {
            "selection_sha256": "same",
            "samples": 152,
            "asr": {
                "surface": {"unique_audio": {"cer": 0.2}},
                "slots": {"name-or-other-text": {"recall_gold_present": 0.5}},
                "timing": {"per_sample_p95_seconds": 2},
                "missing_turns": {},
            },
        }
        candidate = copy.deepcopy(control)
        candidate["asr"]["surface"]["unique_audio"]["cer"] = 0.19
        self.assertFalse(
            paired_filter(control, candidate, control_run, candidate_run)["passed"]
        )
        candidate["asr"]["slots"]["name-or-other-text"]["recall_gold_present"] = 0.51
        candidate["asr"]["timing"]["per_sample_p95_seconds"] = 3
        self.assertTrue(
            paired_filter(control, candidate, control_run, candidate_run)["passed"]
        )
        candidate_run["identity"]["gpu"] = "different"
        with self.assertRaisesRegex(ValueError, "only the adapter"):
            paired_filter(control, candidate, control_run, candidate_run)

    def test_model_requests_exclude_gold_labels_context_and_environment(self):
        row = {
            "id": "synthetic",
            "audio": "audio/current.wav",
            "audio_text": "SECRET_GOLD",
            "label": "SECRET_LABEL",
            "final_state": "SECRET_STATE",
            "context": {"hidden": "SECRET_CONTEXT"},
            "history": [
                {"role": "user", "audio": "audio/prior.wav", "text": "SECRET_HISTORY"},
                {"role": "assistant", "text": "SECRET_ASSISTANT"},
            ],
        }
        requests = audio_requests([row])
        self.assertEqual(
            requests,
            [{"id": "synthetic", "audio": ["audio/prior.wav", "audio/current.wav"]}],
        )
        self.assertNotIn("SECRET", json.dumps(requests))

    def test_history_is_transcribed_in_order_without_cross_sample_cache(self):
        calls = []

        class Backend:
            def transcribe(self, path):
                calls.append(path.name)
                return "synthetic recognized speech"

        request = {"id": "synthetic", "audio": ["audio/past.wav", "audio/now.wav"]}
        for _ in range(2):
            result = transcribe_request(request, Path("synthetic"), Backend())
            self.assertEqual(len(result["asr_segments"]), 2)
        self.assertEqual(calls, ["past.wav", "now.wav"] * 2)

    def test_input_rejects_labels_extra_files_tampering_and_other_partitions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "audio").mkdir()
            (root / "audio/one.wav").write_bytes(b"synthetic audio")
            requests = [{"id": "synthetic", "audio": ["audio/one.wav"]}]

            def write(partition="train-heldout"):
                (root / "requests.json").write_text(json.dumps(requests))
                (root / "manifest.json").write_text(
                    json.dumps(
                        {
                            "kind": "cuda-asr-eval-v1",
                            "partition": partition,
                            "ids": ["synthetic"],
                            "files_sha256": {
                                str(p.relative_to(root)): digest(p)
                                for p in root.rglob("*")
                                if p.is_file() and p.name != "manifest.json"
                            },
                        }
                    )
                )

            write()
            self.assertEqual(verified_requests(root)[1], requests)
            requests[0]["audio_text"] = "gold"
            write()
            with self.assertRaisesRegex(ValueError, "only ordered"):
                verified_requests(root)
            del requests[0]["audio_text"]
            write("dev-B")
            with self.assertRaisesRegex(ValueError, "Only original"):
                verified_requests(root)
            (root / "unexpected.json").write_text("{}")
            write()
            with self.assertRaisesRegex(ValueError, "Unexpected files"):
                verified_requests(root)
            (root / "unexpected.json").unlink()
            write()
            (root / "audio/one.wav").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                verified_requests(root)

    def test_candidate_requires_completed_matching_base_data_and_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "adapter").mkdir()
            (root / "adapter/adapter_model.safetensors").write_bytes(b"synthetic")
            config = {
                "r": 8,
                "lora_alpha": 16,
                "target_modules": ["synthetic.q_proj"],
                "bias": "none",
            }
            (root / "adapter/adapter_config.json").write_text(json.dumps(config))
            summary = {
                "status": "complete",
                "base_parameters": 100,
                "adapter_parameters": 10,
            }
            (root / "summary.json").write_text(json.dumps(summary))
            run = {
                "status": "complete",
                "modules": ["synthetic.q_proj"],
                "provenance": {
                    "model_manifest_sha256": "base",
                    "data_manifest_sha256": "data",
                    "config": {"rank": 8, "alpha": 16},
                },
            }
            (root / "run.json").write_text(json.dumps(run))
            self.assertEqual(
                verified_adapter(root, "base", "data")["adapter_parameters"], 10
            )
            for base, data in [("different", "data"), ("base", "different")]:
                with self.assertRaisesRegex(ValueError, "provenance"):
                    verified_adapter(root, base, data)
            config["target_modules"] = ["other.q_proj"]
            (root / "adapter/adapter_config.json").write_text(json.dumps(config))
            with self.assertRaisesRegex(ValueError, "configuration"):
                verified_adapter(root, "base", "data")

            summary["status"] = "smoke-complete"
            (root / "summary.json").write_text(json.dumps(summary))
            with self.assertRaisesRegex(ValueError, "completed training"):
                verified_adapter(root, "base", "data")

    def test_equivalent_base_requires_export_chain_and_exact_model_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model, evidence = root / "model", root / "evidence"
            model.mkdir()
            evidence.mkdir()
            (model / "model.safetensors").write_bytes(b"synthetic weights")
            reference = {
                "repo_id": "synthetic/asr",
                "revision": "pinned",
                "conversion": "native",
                "converter_sha256": "converter",
                "source_sha256": {"model.safetensors": "source"},
                "files_sha256": {
                    "model.safetensors": digest(model / "model.safetensors")
                },
                "tensor_elements_conservative": 10,
                "byte_preservation": {
                    "payload_sha256": "payload",
                    "tied_values_equal": True,
                },
            }
            (evidence / "download-manifest.json").write_text(json.dumps(reference))
            exported = {
                "status": "export-complete",
                "training_completed": True,
                "base_model": "synthetic/asr",
                "base_revision": "pinned",
                "native_converter_sha256": "converter",
                "source_tensor_sha256": "source",
                "local_equivalent_base_manifest_sha256": digest(
                    evidence / "download-manifest.json"
                ),
                "training_model_manifest_sha256": "historical",
            }
            (evidence / "export.json").write_text(json.dumps(exported))
            (model / "download-manifest.json").write_text(
                json.dumps(reference, sort_keys=True)
            )
            self.assertEqual(equivalent_base_manifest(model, evidence), "historical")
            for key, value in (
                ("revision", "changed"),
                ("converter_sha256", "other"),
                ("files_sha256", {}),
                ("byte_preservation", {}),
            ):
                bad = {**reference, key: value}
                (model / "download-manifest.json").write_text(json.dumps(bad))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    equivalent_base_manifest(model, evidence)
            (model / "download-manifest.json").write_text(json.dumps(reference))
            (model / "model.safetensors").write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "bytes"):
                equivalent_base_manifest(model, evidence)
            (evidence / "download-manifest.json").write_text(
                json.dumps({**reference, "revision": "other"})
            )
            with self.assertRaisesRegex(ValueError, "evidence"):
                equivalent_base_manifest(model, evidence)
