"""Submission partition and public-input safety checks."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from prepare_sub_main_e5 import prepare_selection, prepare_setup, selected_ids


class SubmissionPartitionTests(unittest.TestCase):
    def test_setup_direct_script_resolves_audited_asr_and_llm_support(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            previous = root / "old"
            previous.mkdir()
            (previous / "cuda_asr_handoff.py").write_text(
                "raise RuntimeError('stale ASR-only setup')\n"
            )
            setup = root / "setup"
            prepare_setup(previous, setup)
            probe = setup / "probe.py"
            probe.write_text(
                "from cuda_asr_handoff import asr_binding\n"
                "from cuda_llm_handoff import verify_staged_llm\n"
                "assert asr_binding({'asr': {}}, "
                "{'merged_checkpoints': {'model': {}}}) is None\n"
            )
            env = dict(
                os.environ,
                PYTHONPATH=os.pathsep.join(
                    str(Path(p).resolve()) for p in ("src", "scripts")
                ),
            )
            result = subprocess.run(
                [sys.executable, str(probe)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_three_shards_cover_all_ids_once_in_official_order(self):
        ids = [f"public-{i}" for i in range(634)]
        parts = [selected_ids(ids, str(i)) for i in range(3)]
        self.assertEqual([len(p) for p in parts], [211, 211, 212])
        self.assertEqual([item for part in parts for item in part], ids)
        self.assertEqual(selected_ids(ids, "smoke"), ids[:5])

    def test_incomplete_or_duplicate_official_inputs_are_rejected(self):
        ids = [f"public-{i}" for i in range(634)]
        for bad in (ids[:-1], ids[:-1] + [ids[0]]):
            with self.assertRaises(ValueError):
                selected_ids(bad, "0")

    def test_supervision_is_rejected_before_payload_is_created(self):
        for leak in (
            {"label": {}},
            {"final_state": {}},
            {"audio_text": "gold"},
            {"history": [{"role": "user", "text": "gold"}]},
        ):
            with self.subTest(leak=leak), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                source = root / "public_test"
                source.mkdir()
                rows = [{"id": f"public-{i}"} for i in range(634)]
                rows[0].update(leak)
                (source / "public_test.jsonl").write_text(
                    "".join(json.dumps(r) + "\n" for r in rows)
                )
                with self.assertRaises(ValueError):
                    prepare_selection(root, root / "upload", "smoke")
                self.assertFalse((root / "upload").exists())
