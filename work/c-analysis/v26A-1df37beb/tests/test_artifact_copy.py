import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import artifact_copy


class ArtifactCopyTests(unittest.TestCase):
    def test_large_mac_file_uses_clone_and_preserves_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "model with spaces.bin"
            source.write_bytes(b"original model")
            target = root / "target"
            target.mkdir()

            def clone(command, **kwargs):
                self.assertEqual(command[:3], ["cp", "-c", "-p"])
                self.assertEqual(kwargs, {"check": True})
                shutil.copy2(command[3], command[4])

            with (
                patch.object(artifact_copy.sys, "platform", "darwin"),
                patch.object(artifact_copy, "CLONE_THRESHOLD", 5),
                patch.object(artifact_copy.subprocess, "run", side_effect=clone) as run,
            ):
                output = artifact_copy.copy_artifact(source, target)
            run.assert_called_once()
            self.assertEqual(Path(output).read_bytes(), source.read_bytes())
            Path(output).write_bytes(b"changed copy")
            self.assertEqual(source.read_bytes(), b"original model")

    def test_linux_large_and_mac_small_use_regular_copy(self):
        for platform, size in (("linux", 6), ("darwin", 5)):
            with self.subTest(platform=platform), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                source, target = root / "source", root / "target"
                source.write_bytes(b"x" * size)
                with (
                    patch.object(artifact_copy.sys, "platform", platform),
                    patch.object(artifact_copy, "CLONE_THRESHOLD", 5),
                    patch.object(artifact_copy.subprocess, "run") as run,
                ):
                    artifact_copy.copy_artifact(source, target)
                run.assert_not_called()
                self.assertEqual(target.read_bytes(), source.read_bytes())

    def test_clone_failure_never_falls_back_to_large_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, target = root / "source", root / "target"
            source.write_bytes(b"model bytes")
            with (
                patch.object(artifact_copy.sys, "platform", "darwin"),
                patch.object(artifact_copy, "CLONE_THRESHOLD", 5),
                patch.object(
                    artifact_copy.subprocess,
                    "run",
                    side_effect=subprocess.CalledProcessError(1, ["cp", "-c"]),
                ),
                patch.object(artifact_copy.shutil, "copy2") as copy,
                self.assertRaises(subprocess.CalledProcessError),
            ):
                artifact_copy.copy_artifact(source, target)
            copy.assert_not_called()
            self.assertEqual(source.read_bytes(), b"model bytes")
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
