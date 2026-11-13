import base64
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_jobs import seal


def fixture():
    files = {
        "scripts/train.py": b"pass\n",
        "g1-evaluation/audio.wav": b"audio",
        "pools/GOLD_DEV.jsonl": b'{"id":"train_1"}\n',
    }
    return {
        "job": "test",
        "authorization": "USER-APPROVED v22-A",
        "training": True,
        "hard_wall_seconds": 60,
        "files": {k: base64.b64encode(v).decode() for k, v in files.items()},
        "pins": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
    }


class SharedAssetTests(unittest.TestCase):
    def test_shared_assets_deduplicate_and_restore_exact_plan_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = fixture()
            before = copy.deepcopy(original)
            a = externalize(original, Path(tmp))
            other = {**original, "job": "other", "arm": "D2"}
            b = externalize(other, Path(tmp))
            self.assertEqual(original, before)
            self.assertEqual(a["external_assets"], b["external_assets"])
            self.assertEqual(len(list(Path(tmp).iterdir())), 3)
            self.assertEqual(expand_assets(a, tmp)["files"], original["files"])

    def test_missing_changed_duplicate_and_wrong_file_sets_fail_before_worker(self):
        with tempfile.TemporaryDirectory() as tmp:
            packed = externalize(fixture(), Path(tmp))
            one = packed["external_assets"][0]
            path = Path(tmp) / one["name"]
            content = path.read_bytes()
            path.unlink()
            with self.assertRaisesRegex(ValueError, "one mounted"):
                expand_assets(packed, tmp)
            path.write_bytes(content + b"changed")
            with self.assertRaisesRegex(ValueError, "differs from its pin"):
                expand_assets(packed, tmp)
            path.write_bytes(content)
            wrong = copy.deepcopy(packed)
            wrong["external_assets"].append(one)
            with self.assertRaisesRegex(ValueError, "duplicate file"):
                expand_assets(wrong, tmp)
            wrong = copy.deepcopy(packed)
            wrong["pins"].pop(next(iter(wrong["pins"])))
            with self.assertRaisesRegex(ValueError, "sealed file set"):
                expand_assets(wrong, tmp)

    def test_sealed_notebook_bootstrap_executes_both_input_formats(self):
        for shared in (False, True):
            with self.subTest(shared=shared), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                mounts, output = root / "input", root / "working"
                output.mkdir()
                plan = fixture()
                if shared:
                    plan = externalize(plan, mounts / "shared")
                worker = (
                    "import argparse,json\nfrom pathlib import Path\n"
                    "p=argparse.ArgumentParser();p.add_argument('--plan');a=p.parse_args()\n"
                    f"Path({str(output / 'verified.json')!r}).write_text(Path(a.plan).read_text())\n"
                ).encode()
                staging = mounts / "control"
                seal(plan, worker, staging)
                notebook = json.loads((staging / "kernel/notebook.ipynb").read_text())
                code = "".join(notebook["cells"][0]["source"])
                code = code.replace("/kaggle/input", str(mounts)).replace(
                    "/kaggle/working", str(output)
                )
                process = subprocess.run(
                    [sys.executable, "-c", code],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
                self.assertEqual(process.returncode, 0, process.stderr)
                result = json.loads((output / "verified.json").read_text())
                self.assertEqual(result["files"], fixture()["files"])
                self.assertEqual(
                    json.loads((output / "wall-result.json").read_text())["exit_code"],
                    0,
                )


if __name__ == "__main__":
    unittest.main()
