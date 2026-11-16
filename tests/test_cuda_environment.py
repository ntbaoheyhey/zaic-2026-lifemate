import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cuda_latency import digest, verify_bundle
from submission_runtime import CudaSubmissionSample
from test_submission_runtime import SyntheticEnv


class CudaEnvironmentTests(unittest.TestCase):
    def test_bundle_verifier_never_opens_environment_files_to_hash_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ids = [f"sample-{i}" for i in range(152)]
            data = root / "data/train/train.jsonl"
            data.parent.mkdir(parents=True)
            data.write_text("".join(json.dumps({"id": sid}) + "\n" for sid in ids))
            manifest = root / "dev-a.json"
            manifest.write_text(
                json.dumps(
                    {"dataset_sha256": digest(data), "partitions": {"dev-A": ids}}
                )
            )
            files = {
                "data/train/train.jsonl": digest(data),
                "dev-a.json": digest(manifest),
            }
            for sid in ids:
                relative = f"data/train/train_environment/{sid}/state.json"
                state = root / relative
                state.parent.mkdir(parents=True)
                state.write_text('{"must_not_be_read_by_verifier":true}')
                files[relative] = "legacy-byte-hash-not-opened-at-inference"
            bundle = {
                "files_sha256": files,
                "initial_state_hashes": dict.fromkeys(ids, "runtime-api-hash"),
            }
            (root / "bundle.json").write_text(json.dumps(bundle))

            def guarded_digest(path):
                if "train_environment" in Path(path).parts:
                    raise AssertionError("Only ToolEnv may open environment files")
                return digest(path)

            with patch("cuda_latency.digest", side_effect=guarded_digest):
                self.assertEqual(verify_bundle(root)[1], ids)
            del bundle["initial_state_hashes"]
            (root / "bundle.json").write_text(json.dumps(bundle))
            with self.assertRaisesRegex(ValueError, "initial hash"):
                verify_bundle(root)

    def test_initial_hash_is_checked_through_the_single_sample_environment(self):
        sample = CudaSubmissionSample.__new__(CudaSubmissionSample)
        sample.root = Path(".")
        env = SyntheticEnv()
        sample.runtime = SimpleNamespace(ToolEnv=Mock(return_value=env))
        sample.initial_state_hashes = {"synthetic": env.get_state_hash()}
        with patch.object(env, "get_state_hash", wraps=env.get_state_hash) as get_hash:
            sample.sample_environment("synthetic", lambda event: None)
            get_hash.assert_called()
        sample.runtime.ToolEnv.assert_called_once_with(
            "train", "synthetic", root=Path(".")
        )
        self.assertEqual(env.get_tool_calls(), [])

    def test_changed_initial_state_fails_before_any_agent_call(self):
        sample = CudaSubmissionSample.__new__(CudaSubmissionSample)
        sample.root = Path(".")
        env = SyntheticEnv()
        sample.runtime = SimpleNamespace(ToolEnv=Mock(return_value=env))
        sample.initial_state_hashes = {"synthetic": "different"}
        with self.assertRaisesRegex(ValueError, "Initial state differs"):
            sample.sample_environment("synthetic", lambda event: None)
        sample.runtime.ToolEnv.assert_called_once()
        self.assertEqual(env.get_tool_calls(), [])


if __name__ == "__main__":
    unittest.main()
