import copy
import json
import tempfile
import unittest
from pathlib import Path

from v24_release_worker import digest, qualification_release


class SourceReuseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.inputs, self.source = self.root / "inputs", self.root / "source"
        self.inputs.mkdir()
        self.source.mkdir()
        script = self.source / "fixture.py"
        script.write_text("# Invented corrected source\n")
        self.prior = {"status": "qualification", "source_commit": "old",
                      "source_sha256": {"fixture.py": digest(script)},
                      "models": {"llm": {"pin": "llm"}, "asr": {"pin": "asr"}}}
        (self.inputs / "release.json").write_text(json.dumps(self.prior))
        for name in ("llm", "asr"):
            path = self.inputs / "package/models" / name / "fixture.bin"
            path.parent.mkdir(parents=True)
            path.write_bytes(name.encode())
        self.current = {**self.prior, "source_commit": "corrected"}
        self.write_current()

    def write_current(self):
        (self.source / "release.json").write_text(json.dumps(self.current))
        self.plan = {"source_commit": "corrected",
                     "qualified_release_sha256": digest(self.source / "release.json"),
                     "reused_model_release_sha256": digest(self.inputs / "release.json")}

    def test_new_source_uses_exact_prior_weights_without_changing_inputs(self):
        prior_pin = digest(self.inputs / "release.json")
        result = qualification_release(self.plan, self.inputs, self.source, self.root / "temp")
        self.assertEqual((result / "fixture.py").read_bytes(), (self.source / "fixture.py").read_bytes())
        self.assertEqual((result / "package/models/llm/fixture.bin").read_bytes(), b"llm")
        self.assertEqual(digest(result / "release.json"), self.plan["qualified_release_sha256"])
        self.assertEqual(digest(self.inputs / "release.json"), prior_pin)
        self.assertFalse((self.source / "package/models").exists())

    def test_changed_model_or_controller_is_rejected_before_copying(self):
        original = copy.deepcopy(self.current)
        for key, value in (("models", {"llm": {}, "asr": {}}), ("controller", {"timeout": 99})):
            self.current = {**original, key: value}
            self.write_current()
            with self.assertRaisesRegex(ValueError, "weights or inference contract"):
                qualification_release(self.plan, self.inputs, self.source, self.root / key)
            self.assertFalse((self.root / key).exists())

    def test_changed_source_bytes_are_rejected(self):
        (self.source / "fixture.py").write_text("# Unregistered edit\n")
        with self.assertRaises(ValueError):
            qualification_release(self.plan, self.inputs, self.source, self.root / "temp")

    def test_original_mode_still_uses_the_pinned_mount(self):
        plan = {"qualified_release_sha256": digest(self.inputs / "release.json")}
        self.assertEqual(qualification_release(plan, self.inputs, None, None), self.inputs)
