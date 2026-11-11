import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v20_g1_evaluate import evaluation_rows, sha, verify_fit_checkpoint
from v20_prepare_g1_eval import export_bundle
from v20_score_g1 import gate, score

from lifemate.run_io import RunStore


class G1EvaluationTests(unittest.TestCase):
    def test_visible_export_never_exports_labels_or_audio_gold_text(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "raw"
            train = root / "train"
            (train / "zaic_tools").mkdir(parents=True)
            (train / "zaic_tools/__init__.py").write_text("# kit\n")
            (train / "train_tools_catalog.json").write_text('{"apps":[]}')
            rows = []
            for n in (1, 2):
                sid = f"train_{n:04d}"
                folder = train / "train_environment" / sid
                folder.mkdir(parents=True)
                (folder / "state.json").write_text('{"initial":true}')
                audio = train / "audio" / f"{sid}.wav"
                audio.parent.mkdir(exist_ok=True)
                audio.write_bytes(b"audio fixture")
                rows.append(
                    {
                        "id": sid,
                        "audio": f"audio/{sid}.wav",
                        "audio_text": "GOLD TEXT",
                        "context": {},
                        "history": [],
                        "label": {"secret": "TARGET"},
                        "final_state": "FINAL",
                    }
                )
            previous = train / "audio/train_0002_u1.wav"
            previous.write_bytes(b"historical audio fixture")
            rows[1]["history"] = [
                {"role": "user", "audio": "audio/train_0002_u1.wav"},
                {"role": "assistant", "content": "visible reply"},
            ]
            (train / "train.jsonl").write_text(
                "".join(json.dumps(r) + "\n" for r in rows)
            )
            runtime = SimpleNamespace(
                ToolEnv=lambda *a, **kw: SimpleNamespace(
                    get_state_hash=lambda: "initial"
                )
            )
            output = Path(directory) / "evaluation"
            with patch("v20_prepare_g1_eval.load_runtime", return_value=runtime):
                manifest = export_bundle(
                    root, {"H150": ["train_0001"], "A152": ["train_0002"]}, output
                )
            self.assertNotIn("GOLD TEXT", (output / "audio.jsonl").read_text())
            self.assertIn("GOLD TEXT", (output / "gold.jsonl").read_text())
            self.assertFalse((output / "data/train/audio/train_0001.wav").exists())
            copied = output / "data/train/audio/train_0002_u1.wav"
            self.assertEqual(copied.read_bytes(), previous.read_bytes())
            self.assertEqual(
                manifest["files_sha256"]["data/train/audio/train_0002_u1.wav"],
                sha(previous),
            )
            for p in output.rglob("*.json*"):
                self.assertNotIn('"label":', p.read_text())
                self.assertNotIn("TARGET", p.read_text())
                self.assertNotIn('"final_state":', p.read_text())
            self.assertFalse(manifest["training_eligible"])
            with self.assertRaisesRegex(ValueError, "overwrite"):
                export_bundle(root, manifest["panels"], output)

    def test_runtime_rejects_gold_transcript_in_full_audio_panel(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory)
            ids = [f"train_{i:04d}" for i in range(152)]
            rows = [
                {
                    "id": sid,
                    "audio": "audio/" + sid + ".wav",
                    "context": {},
                    "history": [],
                }
                for sid in ids
            ]
            audio = bundle / "data/train/audio"
            audio.mkdir(parents=True)
            for sid in ids:
                (audio / (sid + ".wav")).write_bytes(b"audio fixture")
            path = bundle / "audio.jsonl"
            path.write_text("".join(json.dumps(r) + "\n" for r in rows))

            def pin():
                (bundle / "manifest.json").write_text(
                    json.dumps(
                        {
                            "panels": {"A152": ids},
                            "files_sha256": {
                                "audio.jsonl": sha(path),
                                **{
                                    str(p.relative_to(bundle)): sha(p)
                                    for p in audio.iterdir()
                                },
                            },
                        }
                    )
                )
                return {"evaluation_manifest_sha256": sha(bundle / "manifest.json")}

            self.assertEqual(len(evaluation_rows(bundle, "audio", pin())[0]), 152)
            rows[0]["audio_text"] = "forbidden gold"
            path.write_text("".join(json.dumps(r) + "\n" for r in rows))
            with self.assertRaisesRegex(ValueError, "nonvisible"):
                evaluation_rows(bundle, "audio", pin())
            rows[0].pop("audio_text")
            rows[0]["history"] = [{"role": "user", "audio": "audio/history.wav"}]
            path.write_text("".join(json.dumps(r) + "\n" for r in rows))
            with self.assertRaises(FileNotFoundError):
                evaluation_rows(bundle, "audio", pin())
            history = audio / "history.wav"
            history.write_bytes(b"history fixture")
            self.assertEqual(len(evaluation_rows(bundle, "audio", pin())[0]), 152)
            manifest = json.loads((bundle / "manifest.json").read_text())
            del manifest["files_sha256"]["data/train/audio/history.wav"]
            (bundle / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "history audio must be pinned"):
                evaluation_rows(
                    bundle,
                    "audio",
                    {"evaluation_manifest_sha256": sha(bundle / "manifest.json")},
                )

    def test_retained_checkpoint_skips_are_scored_but_tampering_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            adapter = root / "fit/epoch-001"
            base = root / "base"
            adapter.mkdir(parents=True)
            base.mkdir()
            (base / "weights").write_bytes(b"base")
            for name in ("adapter_config.json", "adapter_model.safetensors"):
                (adapter / name).write_bytes(b"adapter")
            pins = {p.name: sha(p) for p in adapter.iterdir()}
            record = {"complete": True, "skipped_steps": 4, "adapter_sha256": pins}
            (adapter / "progress.json").write_text(json.dumps(record))
            base_pins = {"weights": sha(base / "weights")}
            (root / "input-provenance.json").write_text(
                json.dumps({"base_pins": base_pins})
            )
            spec = {
                "training_provenance_sha256": sha(root / "input-provenance.json"),
                "adapter_directory": "fit/epoch-001",
                "checkpoint_record": "fit/epoch-001/progress.json",
                "checkpoint_record_sha256": sha(adapter / "progress.json"),
                "adapter_sha256": pins,
                "base_sha256": base_pins,
            }
            self.assertEqual(
                verify_fit_checkpoint(root, base, spec)[1]["skipped_steps"], 4
            )
            (adapter / "adapter_model.safetensors").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "artifact changed"):
                verify_fit_checkpoint(root, base, spec)
            spec["adapter_directory"] = "../escape"
            with self.assertRaisesRegex(ValueError, "escape"):
                verify_fit_checkpoint(root, base, spec)

    def test_gate_and_watchdog_metadata_match_real_runstore(self):
        h = {"complete": True, "score": 60, "execution_errors": 0}
        a = {"complete": True, "score": 34.393463, "execution_errors": 0}
        self.assertEqual(gate(h, a), "PASS")
        self.assertEqual(gate({**h, "score": 59.9}, a), "FALLBACK_PUBLIC")
        self.assertEqual(gate({**h, "complete": False}, a), "INCOMPLETE")
        self.assertEqual(gate(h, {**a, "execution_errors": 1}), "FAIL")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle = root / "bundle"
            bundle.mkdir()
            (bundle / "manifest.json").write_text(
                json.dumps({"panels": {"H150": ["h"], "A152": ["a"]}})
            )
            spec = {
                "alpha": 1.0,
                "evaluation_manifest_sha256": sha(bundle / "manifest.json"),
            }
            spec_path = root / "spec.json"
            spec_path.write_text(json.dumps(spec))
            receipt = hashlib.sha256(
                json.dumps(spec, sort_keys=True).encode()
            ).hexdigest()
            for panel, sid in (("H150", "h"), ("A152", "a")):
                with RunStore(
                    root / f"{panel}.jsonl",
                    {"spec_sha256": sha(spec_path), "fit_receipt": receipt},
                    [sid],
                ) as store:
                    store.append(
                        {"id": sid, "tool_calls": [], "state_hash": None},
                        {"id": sid, "timed_out": True, "execution_error": False},
                    )
            with (
                patch("v20_score_g1.read_jsonl", return_value=[]),
                patch("v20_score_g1.load_runtime"),
                patch("v20_score_g1.tools_from_catalog"),
                patch("v20_score_g1.rollout_metric", side_effect=[h, a]),
            ):
                result = score(root, bundle, root, spec_path, root / "verdict")
            self.assertEqual(result["status"], "PASS")
            self.assertFalse(result["promotion"])
            with self.assertRaisesRegex(ValueError, "overwrite"):
                score(root, bundle, root, spec_path, root / "verdict")


if __name__ == "__main__":
    unittest.main()
