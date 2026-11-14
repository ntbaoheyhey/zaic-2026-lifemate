"""Guard the fixed LLM/source comparator and fail closed on unverified ASR assets."""

import base64
import hashlib
import json
import unittest

from v24_asr_public import delta, replace_asr


class ASRPublicPlanTests(unittest.TestCase):
    def setUp(self):
        self.spec = {"alpha": 1.0, "adapter_directory": "checkpoints/c00001646/adapter",
                     "controller": {"max_steps": 10}, "asr_sha256": {"old": "pin"}}
        payload = {"spec.json": json.dumps(self.spec).encode(),
                   "reference.json": json.dumps({"source_sha256": {"scripts/runner.py": "pinned"}}).encode(),
                   "scripts/runner.py": b"frozen", "asr/obsolete.json": b"old"}
        self.plan = {"job": "before", "training": False, "promotion": False,
                     "files": {k: base64.b64encode(v).decode() for k, v in payload.items()},
                     "pins": {k: hashlib.sha256(v).hexdigest() for k, v in payload.items()}}
        self.metadata = {"config.json": b'{"model_type":"whisper"}'}
        self.candidate = {"name": "W-PL", "parameters_conservative": 1543304960,
                          "files_sha256": {"config.json": hashlib.sha256(self.metadata["config.json"]).hexdigest(),
                                           "model.safetensors": "a" * 64}}

    def test_only_asr_changes_and_delta_reconstructs_the_exact_plan(self):
        frozen = json.dumps(self.plan)
        result = replace_asr(self.plan, self.candidate, self.metadata, job="after")
        self.assertEqual(json.dumps(self.plan), frozen)
        spec = json.loads(base64.b64decode(result["files"]["spec.json"]))
        self.assertEqual({k: v for k, v in spec.items() if k != "asr_sha256"},
                         {k: v for k, v in self.spec.items() if k != "asr_sha256"})
        changes = delta(self.plan, result)
        rebuilt = json.loads(frozen)
        for section in ("files", "pins"):
            rebuilt[section].update(changes[section])
            for key in changes[section + "_removed"]:
                del rebuilt[section][key]
        rebuilt["job"] = changes["job"]
        self.assertEqual(rebuilt, result)

    def test_bad_hash_wrong_llm_and_parameter_limit_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "metadata"):
            replace_asr(self.plan, self.candidate, {"config.json": b"wrong"}, job="after")
        with self.assertRaisesRegex(ValueError, "six billion"):
            replace_asr(self.plan, {**self.candidate, "parameters_conservative": 1588575744}, self.metadata, job="after")
        self.plan["files"]["spec.json"] = base64.b64encode(b'{"alpha":0.5}').decode()
        with self.assertRaisesRegex(ValueError, "comparator"):
            replace_asr(self.plan, self.candidate, self.metadata, job="after")

    def test_source_edit_cannot_be_hidden_in_asset_delta(self):
        result = replace_asr(self.plan, self.candidate, self.metadata, job="after")
        result["pins"]["scripts/runner.py"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "source"):
            delta(self.plan, result)


if __name__ == "__main__":
    unittest.main()
