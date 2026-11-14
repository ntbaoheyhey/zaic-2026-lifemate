import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v20_train_core import cosine_lr
from v22_jobs import digest
from v22_training import (
    batch_positions,
    epoch_rows,
    fingerprint,
    initial_adapter,
    remaining_sources,
    resumed_state,
)
from v25_kb_prepare import configure, label_free_assets
from v25_train_worker import monitor, nonfinite_alarm


class KBTrainingTests(unittest.TestCase):
    def fixture(self):
        counts = {
            "GOLD_ALL": 5,
            "NOISY_ALL": 4,
            "REPLAY_PUBLIC": 2,
            "REPLAY_MASKED": 1,
            "SYNTH": 5,
        }
        pools = {
            name: [
                {"id": f"{name}-{n}", "parent_id": f"train_{n}"} for n in range(count)
            ]
            for name, count in counts.items()
        }
        recipe = {
            "init": "retained",
            "datasets": counts,
            "epochs": None,
            "learning_rate": 5e-5,
            "warmup_ratio": 0.03,
            "gradient_accumulation": 2,
            "seed": 2026,
            "time_cap_hours": 22,
            "final_all_data": True,
        }
        budget = {"source_budget": 1001, "learning_rate": 5e-5, "warmup_ratio": 0.03}
        return configure(recipe, pools, {k: k for k in counts}, budget), pools

    def test_base_initializer_cannot_accidentally_load_parent_adapter(self):
        config, _ = self.fixture()
        self.assertIsNone(initial_adapter(config, None))
        self.assertEqual(initial_adapter(config, Path("saved")), Path("saved/adapter"))
        with self.assertRaisesRegex(ValueError, "cannot import"):
            initial_adapter({**config, "init_adapter": "parent"}, None)
        retained = {"arm": {"init": "C2-best"}, "init_adapter": "retained"}
        self.assertEqual(initial_adapter(retained, None), Path("retained"))

    def test_two_segments_have_the_same_source_order_and_cosine_as_one(self):
        config, pools = self.fixture()
        arm = config["arm"]

        def simulate(state, stop):
            result = []
            start = state["sources_seen"]
            while left := remaining_sources(arm, state, start, stop):
                rows = epoch_rows(arm, pools, state["epoch"], set())
                positions = batch_positions(
                    state["cursor"], len(rows), 2, state["sources_seen"], 720
                )[:left]
                result.append(
                    (
                        [rows[i]["id"] for i in positions],
                        cosine_lr(
                            state["attempted_updates"],
                            config["planned_updates"],
                            peak=arm["learning_rate"],
                            warmup_ratio=arm["warmup_ratio"],
                        ),
                    )
                )
                state["cursor"] = positions[-1] + 1
                state["sources_seen"] += len(positions)
                state["attempted_updates"] += 1
                if state["cursor"] == len(rows):
                    state.update(epoch=state["epoch"] + 1, cursor=0)
            return result

        initial = {
            "epoch": 0,
            "cursor": 0,
            "sources_seen": 0,
            "attempted_updates": 0,
            "fingerprint": fingerprint(arm, config["pool_pins"]),
        }
        whole_state = copy.deepcopy(initial)
        whole = simulate(whole_state, 1001)
        first = simulate(initial, 720)
        state = resumed_state(config, initial)
        second = simulate(state, 1001)
        self.assertEqual(first + second, whole)
        self.assertEqual(state, whole_state)
        self.assertEqual(len(whole), config["planned_updates"])
        self.assertEqual(state["sources_seen"], 1001)
        self.assertFalse(arm["probe_stops_enabled"])
        self.assertNotIn("wave_pilot", config)
        changed = copy.deepcopy(config)
        changed["arm"]["source_budget"] += 1
        with self.assertRaises(ValueError):
            resumed_state(changed, state)

    def test_label_removal_rewrites_manifest_without_exposing_scoring(self):
        files = {}
        for prefix in ("g1-evaluation", "synth-hold"):
            row = {
                "id": "train_fixture",
                "context": {},
                "history": [],
                "audio_text": "Read",
            }
            entries = {
                "gold.jsonl": json.dumps(row).encode(),
                "data/train/train_environment/train_fixture/state.json": b"{}",
                "scoring.jsonl": b'{"private_gold":"retained only on Mac"}',
            }
            files.update({prefix + "/" + k: v for k, v in entries.items()})
            files[prefix + "/manifest.json"] = json.dumps(
                {"files_sha256": {k: digest(v) for k, v in entries.items()}}
            ).encode()
        files["g1-evaluation/audio.jsonl"] = (
            b'{"id":"train_fixture","context":{},"history":[],"audio":"clip.wav"}'
        )
        files["scoring/gold.jsonl"] = b"another local label"
        upload, local = label_free_assets(files)
        self.assertEqual(len(local), 3)
        self.assertFalse(any("scoring" in k for k in upload))
        self.assertNotIn(b"private_gold", b"".join(upload.values()))
        for prefix in ("g1-evaluation", "synth-hold"):
            self.assertNotIn(
                "scoring.jsonl",
                json.loads(upload[prefix + "/manifest.json"])["files_sha256"],
            )
        polluted = dict(files)
        polluted["g1-evaluation/audio.jsonl"] = b'{"id":"train_fixture","label":{}}'
        with self.assertRaisesRegex(ValueError, "nonvisible"):
            label_free_assets(polluted)

    def test_final_arriving_during_intermediate_h20_still_runs_all_panels(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            work = root / "fit"
            work.mkdir()
            (work / "latest.json").write_text('{"checkpoint":"c00000720"}')
            calls = []

            def fake_command(args, env, log, deadline):
                calls.append(args[args.index("--panel") + 1])
                (work / "training-finished.json").write_text(
                    '{"checkpoint":"c00000720"}'
                )
                return 0

            with (
                patch("v25_train_worker.command", side_effect=fake_command),
                patch("v25_train_worker.time.sleep"),
                patch("v25_train_worker.signal.signal"),
            ):
                monitor(root / "config.json", work, 1000, "on")
            self.assertEqual(calls, ["H20", "A152", "SYNTH_HOLD"])

    def test_nonfinite_after_checkpoint_is_not_hidden_by_immutable_record(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            checkpoint = work / "checkpoints/c00000720"
            checkpoint.mkdir(parents=True)
            (checkpoint / "training.json").write_text(
                '{"state":{"nonfinite_loss":false}}'
            )
            with self.assertRaisesRegex(ValueError, "segment record"):
                nonfinite_alarm(work)
            segment = work / "segment-from-00000000.json"
            segment.write_text('{"state":{"nonfinite_loss":true}}')
            self.assertTrue(nonfinite_alarm(work))
            segment.write_text('{"state":{"nonfinite_loss":false}}')
            self.assertFalse(nonfinite_alarm(work))

    def test_failed_intermediate_panel_cannot_be_counted_as_final_success(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / "latest.json").write_text('{"checkpoint":"c00000720"}')
            with (
                patch("v25_train_worker.command", return_value=1),
                patch("v25_train_worker.signal.signal"),
                self.assertRaisesRegex(RuntimeError, "incomplete"),
            ):
                monitor(work / "config.json", work, 1000, "on")


if __name__ == "__main__":
    unittest.main()
