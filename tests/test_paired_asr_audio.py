import copy
import json
import os
import subprocess
import tempfile
import unittest
import venv
from pathlib import Path
from unittest.mock import patch

import paired_asr_audio as pair
from gipformer_g1_bootstrap import stage_candidate, verify_parent_requirements
from gipformer_package import (
    MODEL_SPEC,
    NATIVE_SPEC,
    checkpoint_provenance,
    verify_spec,
    worker_settings,
)
from prepare_paired_asr_audio import frozen_precision


def packages():
    control = {
        "asr_directory": "models/asr",
        "asr": {"repo_id": "Qwen"},
        "config": {"fewshot_token_budget": 2048, "timeout": 30},
        "model": {"revision": "frozen-main200"},
        "model_key": "qwen3.5-4b",
        "model_directory": "models/llm",
        "fewshot": {"bank": "frozen"},
        "merged_checkpoints": {
            "asr": {"parameters": pair.ARMS["asr2"]},
            "model": {"checkpoint": "200"},
        },
        "files_sha256": {
            "src/lifemate/native_agent.py": "frozen",
            "models/asr/weight": "asr2",
        },
    }
    candidate = copy.deepcopy(control)
    candidate.update(asr_backend="gipformer", asr=MODEL_SPEC, native_asr=NATIVE_SPEC)
    candidate["merged_checkpoints"].pop("asr")
    candidate["files_sha256"]["models/asr/weight"] = "gipformer"
    return control, candidate


class PairedASRTests(unittest.TestCase):
    def test_native_interpreter_retains_real_venv_site_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            native = root / "native"
            venv.EnvBuilder(with_pip=False, symlinks=True).create(native)
            python = native / "bin/python"
            self.assertTrue(python.is_symlink())
            environment = {
                k: v
                for k, v in os.environ.items()
                if k not in {"PYTHONHOME", "PYTHONPATH"}
            }
            purelib = Path(
                subprocess.check_output(
                    [
                        str(python),
                        "-c",
                        "import sysconfig; print(sysconfig.get_path('purelib'))",
                    ],
                    env=environment,
                    text=True,
                    timeout=30,
                ).strip()
            )
            (purelib / "g1_venv_sentinel.py").write_text("VALUE = 'venv-only'\n")
            icefall = root / "icefall"
            recipe = icefall / "egs/librispeech/ASR/zipformer/train.py"
            recipe.parent.mkdir(parents=True)
            recipe.touch()
            _, candidate = packages()
            settings = worker_settings(candidate, python, icefall)
            result = subprocess.run(
                [
                    settings["gipformer_python"],
                    "-c",
                    "import g1_venv_sentinel, json, sys; "
                    "print(json.dumps([sys.prefix, g1_venv_sentinel.VALUE]))",
                ],
                env=environment,
                text=True,
                capture_output=True,
                timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), [str(native), "venv-only"])

    def test_native_installer_cannot_change_parent_inference_dependencies(self):
        reference = "torch==2.11.0+cu130\nnumpy==2.1.3\n"
        verify_parent_requirements(reference, reference + "uv==0.9.7\n")
        for changed in ("numpy==1.26.4\n", reference + "extra-model==1.0\n"):
            with self.assertRaises(ValueError):
                verify_parent_requirements(reference, changed)

    def test_candidate_cannot_keep_qwen_identity_or_omit_frozen_head_count(self):
        _, candidate = packages()
        verify_spec(candidate)
        for key, value in (
            ("asr", {**MODEL_SPEC, "base_parameter_count": 68_625_511}),
            ("native_asr", {**NATIVE_SPEC, "selected_epoch": 1}),
            ("merged_checkpoints", {"asr": {}}),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_spec({**candidate, key: value})
        with (
            patch(
                "gipformer_package.verify_export",
                return_value={"files_sha256": {"model.pt": "weights"}},
            ),
            patch(
                "gipformer_package.digest", return_value=NATIVE_SPEC["manifest_sha256"]
            ),
        ):
            record = checkpoint_provenance(Path("native"), candidate)
        self.assertEqual(record["backend"], "gipformer")
        self.assertEqual(record["tensor_elements_conservative"], 69_651_511)
        self.assertEqual(record["manifest"]["repo_id"], MODEL_SPEC["repo_id"])

    def test_native_runtime_is_required_and_forbidden_on_control(self):
        control, candidate = packages()
        self.assertEqual(worker_settings(control, None, None), {})
        for package, python, icefall in (
            (candidate, None, None),
            (control, "python", "icefall"),
        ):
            with self.assertRaises(ValueError):
                worker_settings(package, python, icefall)

    def test_only_asr_can_change_in_paired_packages(self):
        control, candidate = packages()
        pair.check_pair(control, candidate)
        changes = [
            ("config", {"fewshot_token_budget": 0}),
            ("fewshot", {"bank": "new"}),
            ("model", {"revision": "201"}),
            (
                "files_sha256",
                {**candidate["files_sha256"], "src/lifemate/native_agent.py": "new"},
            ),
        ]
        for key, value in changes:
            with self.subTest(key=key), self.assertRaises(ValueError):
                pair.check_pair(control, {**candidate, key: value})

    def test_both_preflights_must_pass_before_any_full_stage(self):
        for fail_at in (None, -1, 0, 1):
            with self.subTest(fail_at=fail_at), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                calls = []
                events = []

                def abi(*args, **kwargs):
                    events.append("abi")
                    if fail_at == -1:
                        raise RuntimeError("native ABI failure")

                def run(command, **kwargs):
                    self.assertEqual(events[0], "abi")
                    calls.append(command)
                    if fail_at == len(calls) - 1:
                        raise RuntimeError("preflight failure")

                with (
                    patch.object(pair, "verify_package", side_effect=packages()),
                    patch.object(pair, "verify_bundle"),
                    patch.object(
                        pair, "digest", return_value=pair.CONTROL_BUNDLE_SHA256
                    ),
                    patch.object(
                        pair,
                        "read_jsonl",
                        return_value=[{"id": str(i)} for i in range(152)],
                    ),
                    patch.object(pair, "check_stage", return_value={"passed": True}),
                    patch.object(pair, "check_native_abi", side_effect=abi),
                ):
                    kwargs = (
                        {"asr2": root / "asr2", "gipformer": root / "candidate"},
                        root,
                        root / "output",
                        {},
                        [0, 4, 50, 151],
                        {"python": "isolated", "icefall": "pinned"},
                        "full",
                    )
                    if fail_at is None:
                        pair.run_pair(*kwargs, run=run)
                        self.assertEqual(len(calls), 4)
                    else:
                        with self.assertRaises(RuntimeError):
                            pair.run_pair(*kwargs, run=run)
                        self.assertEqual(len(calls), fail_at + 1)
                for call in calls[:2]:
                    self.assertIn("--dev-a-indices", call)
                for call in calls[2:]:
                    self.assertNotIn("--dev-a-indices", call)
                if len(calls) > 1:
                    self.assertNotIn("--gipformer-python", calls[0])
                    self.assertIn("--gipformer-python", calls[1])

    def test_abi_check_uses_effective_worker_settings_and_requires_success(self):
        for passed in (True, False):
            with self.subTest(passed=passed), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                settings = {
                    "gipformer_python": "/native/bin/python",
                    "gipformer_icefall": "/native/icefall",
                }

                def run(command, **kwargs):
                    self.assertEqual(command[0], settings["gipformer_python"])
                    self.assertEqual(
                        command[command.index("--expected-python") + 1], command[0]
                    )
                    self.assertEqual(kwargs["env"]["PYTHONPATH"], str(root / "src"))
                    self.assertEqual(kwargs["env"]["CUDA_VISIBLE_DEVICES"], "0")
                    (root / "native-abi.json").write_text(
                        json.dumps({"passed": passed, "model_weights_loaded": False})
                    )

                _, candidate = packages()
                native = {"python": "supplied-python", "icefall": "supplied-icefall"}
                with patch.object(
                    pair, "worker_settings", return_value=settings
                ) as effective:
                    if passed:
                        self.assertTrue(
                            pair.check_native_abi(
                                root, candidate, native, root, run=run
                            )["passed"]
                        )
                    else:
                        with self.assertRaises(RuntimeError):
                            pair.check_native_abi(
                                root, candidate, native, root, run=run
                            )
                    effective.assert_called_once_with(
                        candidate, native["python"], native["icefall"]
                    )

    def test_precision_backport_preserves_historical_timeout_branch(self):
        frozen = (
            'def __init__(self, model, context_limit=16384, cuda_attention="auto"):\n'
            "    dtype = cuda_dtype(torch)\n"
            "    if time.monotonic() >= deadline:\n        raise TimeoutError()\n"
        )
        result = frozen_precision(frozen, "backends.py")
        self.assertIn("if time.monotonic() >= deadline:\n", result)
        self.assertNotIn("and not ended", result)
        self.assertEqual(
            result.replace(', precision="auto"', "").replace(
                ", precision=precision", ""
            ),
            frozen,
        )

    def test_native_staging_drops_qwen_weights_and_uses_shared_llm_inode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            control, native, candidate = (
                root / "control",
                root / "native",
                root / "candidate",
            )
            control.mkdir()
            native.mkdir()
            spec, _ = packages()
            spec["files_sha256"] = {"shared.txt": "same", "models/asr/weight": "qwen"}
            (control / "shared.txt").write_text("shared")
            (control / "package.json").write_text(json.dumps(spec))
            (native / "ASR_RUNTIME.json").write_text(
                json.dumps({"files_sha256": {"model.pt": "native"}})
            )
            (native / "model.pt").write_text("native")

            def digest(path):
                return (
                    NATIVE_SPEC["manifest_sha256"]
                    if Path(path).name == "ASR_RUNTIME.json"
                    else "native"
                )

            with patch("gipformer_g1_bootstrap.digest", side_effect=digest):
                staged = stage_candidate(
                    control,
                    candidate,
                    native,
                    {"native_spec": NATIVE_SPEC, "native_model": MODEL_SPEC},
                )
            verify_spec(staged)
            self.assertEqual(
                (control / "shared.txt").stat().st_ino,
                (candidate / "shared.txt").stat().st_ino,
            )
            self.assertFalse((candidate / "models/asr/weight").exists())
            self.assertEqual(staged["conservative_tensor_total"], 4_608_917_047)


if __name__ == "__main__":
    unittest.main()
