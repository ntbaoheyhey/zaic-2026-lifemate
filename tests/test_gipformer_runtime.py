import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from types import SimpleNamespace

from cuda_audio import CudaAudioSample

from lifemate.gipformer_asr import GipformerASR
from lifemate.gipformer_runtime import PARAMETERS, digest, verify_export
from lifemate.gipformer_worker import serve
from gipformer_runtime_probe import select_preflight, validate_reference


class GipformerExportTests(unittest.TestCase):
    def test_cuda_handler_rejects_hints_before_loading_and_counts_native_parameters(
        self,
    ):
        settings = {
            "asr_backend": "gipformer",
            "asr_model": "v3",
            "gipformer_python": "native-python",
            "gipformer_icefall": "pinned-source",
            "gipformer_manifest_sha256": "sha",
            "config": {"asr_context_from_env": True},
        }
        with patch("cuda_audio.CudaSubmissionSample.__init__") as initialize:
            with self.assertRaisesRegex(ValueError, "context"):
                CudaAudioSample(settings)
            initialize.assert_not_called()
        settings["config"]["asr_context_from_env"] = False

        def initialize(sample, settings):
            sample.tensor_count = 4_539_265_536
            sample.backend = SimpleNamespace(start_sample=lambda: None)

        with (
            patch("cuda_audio.CudaSubmissionSample.__init__", initialize),
            patch(
                "lifemate.gipformer_asr.GipformerASR",
                return_value=SimpleNamespace(parameters=PARAMETERS),
            ),
        ):
            sample = CudaAudioSample(settings)
            self.assertEqual(sample.tensor_count + sample.asr_count, 4_608_917_047)

    def test_native_input_error_is_counted_and_worker_reload_requested(self):
        sample = CudaAudioSample.__new__(CudaAudioSample)
        sample.root, sample.split, sample.catalog = Path("."), "train", {}
        sample.config = {"context_limit": 100, "timeout": 30}
        sample.backend = object()
        sample.asr = SimpleNamespace(peak_allocated_gib=0, healthy=False)
        sample.tensor_count, sample.asr_count = 1, PARAMETERS
        sample.reset_memory_peak, sample.sample_environment = Mock(), Mock()
        with patch(
            "lifemate.pipeline.run_sample",
            return_value=(
                {"tool_calls": [], "state_hash": "actual"},
                {"error": "ASR failed", "timed_out": False},
                None,
            ),
        ):
            result = sample({"id": "synthetic"}, lambda value: None)
        self.assertTrue(result["reload_worker"])
        self.assertTrue(result["trace"]["execution_error"])
        self.assertEqual(result["prediction"]["state_hash"], "actual")

    def test_preflight_covers_duration_extremes_and_full_reference_order(self):
        rows = [{"audio": str(i), "seconds": i % 9 + 1} for i in range(350)]
        selected = select_preflight(rows)
        self.assertEqual(len(selected), 4)
        self.assertEqual(min(rows[i]["seconds"] for i in selected), 1)
        self.assertEqual(max(rows[i]["seconds"] for i in selected), 9)
        reference = [{"index": i} for i in range(350)]
        validate_reference(rows, reference)
        with self.assertRaisesRegex(ValueError, "order"):
            validate_reference(rows, reference[::-1])
        with self.assertRaisesRegex(ValueError, "complete"):
            validate_reference(rows[:4], reference[:4])

    def test_pinned_bytes_uppercase_and_real_parameter_count_are_required(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            files = {}
            for name in (
                "model.pt",
                "architecture.json",
                "bpe.model",
                "tokens.txt",
                "config.json",
            ):
                (root / name).write_bytes(name.encode())
                files[name] = digest(root / name)
            record = {
                "model_key": "gipformer15",
                "family": "gipformer",
                "sample_rate": 16000,
                "fine_tuned": True,
                "selected_epoch": 2,
                "provenance": {
                    "base_parameters": PARAMETERS,
                    "model_spec": {"label_case": "uppercase"},
                },
                "files_sha256": files,
            }
            manifest = root / "ASR_RUNTIME.json"

            def write(value):
                manifest.write_text(json.dumps(value))
                return digest(manifest)

            with patch("lifemate.gipformer_runtime.MODEL_SHA256", files["model.pt"]):
                pin = write(record)
                self.assertEqual(verify_export(root, pin), record)
                with self.assertRaisesRegex(ValueError, "manifest"):
                    verify_export(root, "0" * 64)
                for key, value in [
                    ("base_parameters", PARAMETERS - 1),
                    ("model_spec", {"label_case": "lowercase"}),
                ]:
                    changed = copy.deepcopy(record)
                    changed["provenance"][key] = value
                    with self.assertRaisesRegex(ValueError, "noncollapsed"):
                        verify_export(root, write(changed))
                pin = write(record)
                (root / "model.pt").write_bytes(b"corrupt")
                with self.assertRaisesRegex(ValueError, "checksum"):
                    verify_export(root, pin)

    def test_worker_errors_do_not_echo_private_input_and_next_request_continues(self):
        class Backend:
            parameters = PARAMETERS

            def transcribe(self, path, deadline):
                if path == "bad":
                    raise ValueError("PRIVATE SAMPLE")
                return "xin chao", 0.25

        source = io.StringIO(
            "\n".join(
                json.dumps({"id": i, "path": path, "deadline": None})
                for i, path in [(1, "bad"), (2, "ok")]
            )
        )
        output = io.StringIO()
        serve(Backend(), source, output)
        self.assertNotIn("PRIVATE SAMPLE", output.getvalue())
        rows = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(rows[1], {"id": 1, "error": "ValueError"})
        self.assertEqual(rows[2]["text"], "xin chao")


class GipformerIPCTests(unittest.TestCase):
    def start_fake(self, body):
        code = (
            "import json,sys,time\n"
            f"print(json.dumps(dict(ready=True, parameters={PARAMETERS}, protocol=1)), flush=True)\n"
            "for line in sys.stdin:\n"
            " request=json.loads(line)\n" + body
        )
        real = subprocess.Popen

        def launch(command, **kwargs):
            return real([sys.executable, "-u", "-c", code], **kwargs)

        with patch("lifemate.gipformer_asr.subprocess.Popen", side_effect=launch):
            client = GipformerASR(
                "unused",
                python=sys.executable,
                icefall="unused",
                manifest_sha256="unused",
            )
        self.addCleanup(client.close)
        return client

    def test_silence_warmup_empty_real_request_and_next_sample(self):
        client = self.start_fake(
            " text='' if request['id'] < 3 else 'XIN CHAO'\n"
            " print(json.dumps(dict(id=request['id'], text=text, peak_allocated_gib=0.25)), flush=True)\n"
        )
        self.assertEqual(client.warmup("silence.wav"), "")
        with self.assertRaisesRegex(ValueError, "Empty ASR"):
            client.transcribe("sample.wav")
        self.assertTrue(client.healthy)
        self.assertEqual(client.transcribe("next.wav"), "XIN CHAO")
        self.assertEqual(client.peak_allocated_gib, 0.25)
        with self.assertRaisesRegex(ValueError, "contextual"):
            client.transcribe("next.wav", context="hint")

    def test_deadline_kills_worker_and_prevents_stale_reply(self):
        client = self.start_fake(" time.sleep(10)\n")
        started = time.monotonic()
        with self.assertRaises(TimeoutError):
            client.transcribe("sample.wav", deadline=started + 0.1)
        self.assertLess(time.monotonic() - started, 2)
        self.assertFalse(client.healthy)

    def test_wrong_response_id_is_not_accepted(self):
        client = self.start_fake(
            " print(json.dumps(dict(id=99,text='WRONG',peak_allocated_gib=0)), flush=True)\n"
        )
        with self.assertRaisesRegex(RuntimeError, "different request"):
            client.transcribe("sample.wav")
        self.assertFalse(client.healthy)

    @unittest.skipUnless(sys.platform == "linux", "Linux parent-death contract")
    def test_native_child_dies_when_watchdog_parent_is_killed(self):
        child_code = (
            "import os,sys,time; from lifemate.gipformer_worker import bind_parent; "
            "bind_parent(int(sys.argv[1])); print(os.getpid(),flush=True); time.sleep(60)"
        )
        parent_code = (
            "import subprocess,sys,os,time; "
            f"p=subprocess.Popen([sys.executable,'-c',{child_code!r},str(os.getpid())]); "
            "p.wait()"
        )
        parent = subprocess.Popen(
            [sys.executable, "-u", "-c", parent_code], stdout=subprocess.PIPE, text=True
        )
        try:
            child_pid = int(parent.stdout.readline())
            parent.kill()
            parent.wait(timeout=5)
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                stat = Path(f"/proc/{child_pid}/stat")
                if not stat.exists() or stat.read_text().split()[2] == "Z":
                    break
                time.sleep(0.02)
            else:
                os.kill(child_pid, 9)
                self.fail("ASR survived its watchdog parent")
        finally:
            if parent.poll() is None:
                parent.kill()
            parent.wait(timeout=5)
            parent.stdout.close()
