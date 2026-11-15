import base64
import copy
import hashlib
import json
import tempfile
import unittest
import zlib
from pathlib import Path

from v22_release_prepare import dockerfile_recipe
from v24_release_prepare import overlay, restore
from v26_release_config import (
    CONFIG_PATH,
    DEFAULT_WEIGHTS,
    FLAGS,
    configuration,
    read_config,
)
from v26_release_stage import stage_config


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ConfigSourceStagingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "source"
        (self.source / "package/scripts").mkdir(parents=True)
        self.script = self.source / "package/scripts/entry.py"
        self.script.write_text("# Invented inference source fixture\n")
        dockerfile = self.source / "Dockerfile"
        dockerfile.write_text("FROM scratch\nWORKDIR /code\nCOPY package/ package/\n")
        self.release = {
            "status": "source-only", "source_commit": "fixture-source-commit",
            "controller": {"timeout": 30, "soft_deadline_seconds": 27},
            "source_sha256": {name: digest(self.source / name) for name in [
                "Dockerfile", "package/scripts/entry.py",
            ]},
        }
        self.write_manifest()
        self.config = configuration(dict.fromkeys(FLAGS, False))

    def write_manifest(self):
        (self.source / "release.json").write_text(json.dumps(self.release))

    def snapshot(self):
        return {str(p.relative_to(self.source)): p.read_bytes()
                for p in self.source.rglob("*") if p.is_file()}

    def test_config_and_dockerfile_survive_source_overlay_without_changing_s1(self):
        # Unpinned local artifacts, including weights, must not enter source transport.
        (self.source / "unrelated.weights").write_bytes(b"do not copy")
        before = self.snapshot()
        output = self.root / "staged"
        result = stage_config(self.source, output, self.config)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((output / "unrelated.weights").exists())
        self.assertEqual(read_config(output, result), self.config)
        self.assertEqual(result["controller"], self.release["controller"])
        self.assertEqual(result["source_commit"], self.release["source_commit"])
        copies = [json.loads(line[5:]) for line in (output / "Dockerfile").read_text().splitlines()
                  if line.startswith("COPY [")]
        self.assertEqual(copies, [[CONFIG_PATH, CONFIG_PATH], ["Dockerfile", "Dockerfile"]])
        baseline = self.root / "baseline.zlib"
        baseline.write_bytes(zlib.compress(json.dumps({
            "files": {"scripts/entry.py": base64.b64encode(self.script.read_bytes()).decode()},
            "pins": {"scripts/entry.py": digest(self.script)},
        }).encode()))
        payload = overlay(output, baseline, digest(baseline))
        restored = self.root / "restored"
        self.assertEqual(restore(payload, baseline, restored), result)
        for name in [*result["source_sha256"], "release.json"]:
            self.assertEqual((restored / name).read_bytes(), (output / name).read_bytes())

    def test_configured_weight_directories_outside_package_are_copied_explicitly(self):
        config = configuration(dict.fromkeys(FLAGS, False),
                               {"llm": "weights/challenger one", "asr": DEFAULT_WEIGHTS["asr"]})
        output = self.root / "custom"
        result = stage_config(self.source, output, config)
        copies = [json.loads(line[5:]) for line in (output / "Dockerfile").read_text().splitlines()
                  if line.startswith("COPY [")]
        self.assertIn(["weights/challenger one/", "weights/challenger one/"], copies)
        self.assertEqual(read_config(output, result)["weights"], config["weights"])
        self.assertFalse((output / "weights").exists())

    def test_portal_recipe_keeps_real_code_directory_and_one_self_copy(self):
        recipe = dockerfile_recipe()
        (self.source / "Dockerfile").write_text(recipe)
        self.release["source_sha256"]["Dockerfile"] = digest(self.source / "Dockerfile")
        self.write_manifest()
        output = self.root / "portal"
        result = stage_config(self.source, output, self.config)
        staged = (output / "Dockerfile").read_text()
        self.assertLess(staged.index("WORKDIR /code"), staged.index("COPY package/"))
        self.assertEqual(staged.count('COPY ["Dockerfile", "Dockerfile"]'), 1)
        self.assertNotIn("ln -s", staged)
        self.assertIn("chmod 755 /code/predict.sh /code/start_jupyter.sh", staged)
        runtime_copies = staged.split("WORKDIR /code\n", 1)[1]
        self.assertIn("COPY release.json runtime-requirements.txt ./", runtime_copies)
        self.assertEqual(result["source_sha256"]["Dockerfile"], digest(output / "Dockerfile"))

    def test_qualified_sealed_or_already_configured_inputs_remain_untouched(self):
        for status in ("qualification", "sealed"):
            self.release["status"] = status
            self.write_manifest()
            before = self.snapshot()
            with self.subTest(status=status), self.assertRaises(ValueError):
                stage_config(self.source, self.root / status, self.config)
            self.assertEqual(self.snapshot(), before)
            self.assertFalse((self.root / status).exists())
        self.release["status"] = "source-only"
        self.release["controller_config"] = CONFIG_PATH
        self.write_manifest()
        with self.assertRaises(ValueError):
            stage_config(self.source, self.root / "configured", self.config)
        self.assertFalse((self.root / "configured").exists())

    def test_invalid_config_or_changed_source_fails_before_creating_output(self):
        invalid = copy.deepcopy(self.config)
        invalid["weights"]["llm"] = "../outside"
        for config in (invalid, {**self.config, "timeout": 50}):
            with self.assertRaises(ValueError):
                stage_config(self.source, self.root / "rejected", config)
            self.assertFalse((self.root / "rejected").exists())
        self.script.write_text("# changed source\n")
        with self.assertRaises(ValueError):
            stage_config(self.source, self.root / "changed", self.config)
        self.assertFalse((self.root / "changed").exists())


if __name__ == "__main__":
    unittest.main()
