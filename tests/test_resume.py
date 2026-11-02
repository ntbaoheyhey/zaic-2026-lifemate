import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from lifemate.cli import run_inference
from lifemate.run_io import RunStore


def metadata():
    return {
        "config": {"split": "train", "timeout": 30},
        "source_sha256": {"agent.py": "original"},
        "dataset_sha256": "data",
        "models": {"revision": "pinned"},
        "selection_sha256": "selected",
        "manifest_sha256": "manifest",
        "transcripts_sha256": None,
        "mode": "live-audio",
    }


def prediction(ident):
    return {"id": ident, "tool_calls": [], "state_hash": "hash"}


def trace(ident):
    return {
        "id": ident,
        "asr_segments": [{"audio": f"audio/{ident}.wav", "text": "synthetic speech"}],
    }


class ResumeTests(unittest.TestCase):
    def test_cli_resume_only_runs_unfinished_ids_and_skips_loading_when_complete(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "train").mkdir()
            (root / "train/train.jsonl").write_text("synthetic dataset identity")
            out = root / "result.jsonl"
            args = SimpleNamespace(
                output=str(out),
                resume=False,
                model="synthetic-model",
                backend="mlx",
                context_limit=16384,
                manifest=None,
                transcripts=None,
                controller="baseline",
                timeout=30,
                max_steps=10,
                max_tokens=256,
                split="train",
            )
            rows = [{"id": ident} for ident in ["a", "b", "c"]]
            opened = []
            runtime = SimpleNamespace(
                ToolEnv=lambda split, ident, root: opened.append(ident)
            )
            interrupted = [False]

            def sample(row, *args, **kwargs):
                if row["id"] == "b" and not interrupted[0]:
                    interrupted[0] = True
                    raise KeyboardInterrupt()
                return (
                    prediction(row["id"]),
                    {"elapsed_seconds": 0.1, "stop_reason": "done"},
                    None,
                )

            with (
                patch("lifemate.backends.load_backend") as loader,
                patch("lifemate.cli.load_runtime", return_value=runtime),
                patch("lifemate.pipeline.run_sample", side_effect=sample),
                patch("builtins.print"),
            ):
                with self.assertRaises(KeyboardInterrupt):
                    run_inference(args, rows, root, "train", {}, {}, None, None)
                args.resume = True
                run_inference(args, rows, root, "train", {}, {}, None, None)
                run_inference(args, rows, root, "train", {}, {}, None, None)
                self.assertEqual(loader.call_count, 2)
            self.assertEqual(opened, ["a", "b", "b", "c"])
            self.assertEqual(
                [json.loads(s)["id"] for s in out.read_text().splitlines()],
                ["a", "b", "c"],
            )

    def test_interrupted_last_line_and_orphan_resume_without_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "run.jsonl"
            with RunStore(out, metadata(), ["a", "b", "c"]) as store:
                store.append(prediction("a"), trace("a"))
            with out.open("a") as f:
                f.write(json.dumps(prediction("b")) + '\n{"id":')
            with RunStore(out, metadata(), ["a", "b", "c"], resume=True) as store:
                self.assertEqual(store.completed, ["a"])
                self.assertEqual(set(store.transcripts), {"audio/a.wav"})
                for ident in ["b", "c"]:
                    store.append(prediction(ident), trace(ident))
            rows = [json.loads(line) for line in out.read_text().splitlines()]
            self.assertEqual([r["id"] for r in rows], ["a", "b", "c"])
            self.assertTrue(list(Path(folder).glob("*.interrupted-*")))
            with RunStore(out, metadata(), ["a", "b", "c"], resume=True) as store:
                self.assertEqual(store.completed, ["a", "b", "c"])

    def test_fresh_development_resume_and_orphans_without_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "fresh.jsonl"
            with RunStore(out, metadata(), ["a"], resume=True) as store:
                store.append(prediction("a"), trace("a"))
            with RunStore(out, metadata(), ["a"], resume=True) as store:
                self.assertEqual(store.completed, ["a"])
        for suffix in (".jsonl", ".traces.jsonl", ".asr.json"):
            with self.subTest(suffix=suffix), tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / "orphan.jsonl"
                artifact = out.with_suffix(suffix)
                artifact.write_bytes(b"preserve")
                with (
                    self.assertRaisesRegex(ValueError, "without run.json"),
                    RunStore(out, metadata(), ["a"], resume=True),
                ):
                    pass
                self.assertEqual(artifact.read_bytes(), b"preserve")

    def test_fresh_public_resume_is_still_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            meta = metadata()
            meta["config"]["split"] = "public_test"
            out = Path(folder) / "public.jsonl"
            with (
                self.assertRaisesRegex(ValueError, "development"),
                RunStore(out, meta, ["a"], resume=True),
            ):
                pass
            self.assertFalse(out.exists())

    def test_mismatched_provenance_never_repairs_existing_output(self):
        for key in [
            "config",
            "source_sha256",
            "dataset_sha256",
            "models",
            "selection_sha256",
            "manifest_sha256",
            "transcripts_sha256",
        ]:
            with self.subTest(key=key), tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / "run.jsonl"
                with RunStore(out, metadata(), ["a"]):
                    pass
                out.write_bytes(b'{"id":')
                changed = copy.deepcopy(metadata())
                if key == "config":
                    changed[key]["timeout"] = 60
                else:
                    changed[key] = "different"
                with (
                    self.assertRaisesRegex(ValueError, "mismatch"),
                    RunStore(out, changed, ["a"], resume=True),
                ):
                    pass
                self.assertEqual(out.read_bytes(), b'{"id":')

    def test_middle_corruption_and_duplicate_ids_are_rejected(self):
        for content in [
            "broken\n" + json.dumps(prediction("a")),
            "\n".join([json.dumps(prediction("a"))] * 2),
        ]:
            with self.subTest(content=content), tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / "run.jsonl"
                with RunStore(out, metadata(), ["a", "b"]):
                    pass
                out.write_text(content)
                with (
                    self.assertRaises(ValueError),
                    RunStore(out, metadata(), ["a", "b"], resume=True),
                ):
                    pass
                self.assertEqual(out.read_text(), content)

    def test_second_writer_and_implicit_overwrite_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "run.jsonl"
            with (
                RunStore(out, metadata(), ["a"]),
                self.assertRaises(BlockingIOError),
                RunStore(out, metadata(), ["a"], resume=True),
            ):
                pass
            with self.assertRaises(ValueError), RunStore(out, metadata(), ["a"]):
                pass

    def test_test_split_resume_does_not_recreate_runtime(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "run.jsonl"
            meta = metadata()
            meta["config"]["split"] = "public_test"
            with RunStore(out, meta, ["a"]):
                pass
            with (
                self.assertRaisesRegex(ValueError, "development"),
                RunStore(out, meta, ["a"], resume=True),
            ):
                pass
