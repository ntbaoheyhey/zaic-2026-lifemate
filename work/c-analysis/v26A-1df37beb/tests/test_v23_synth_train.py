import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_evaluate import pending_panels, retained_checkpoints
from v22_training import batch_positions, epoch_rows, fingerprint, resumed_state
from v23_synth_hold import encoded, evaluation_inputs, hold_assets
from v23_synth_train import configure_synth, mixed_arm

from lifemate.run_io import atomic_json


class SyntheticContinuationTests(unittest.TestCase):
    def setUp(self):
        self.arm = {
            "datasets": {
                "GOLD_ALL": "all",
                "NOISY_ALL": "all",
                "REPLAY_PUBLIC": 450,
                "REPLAY_MASKED": 250,
            },
            "final_all_data": True,
            "seed": 2026,
            "learning_rate": 2.5e-5,
            "gradient_accumulation": 4,
            "warmup_ratio": 0.03,
            "epochs": None,
        }
        self.sizes = {
            "GOLD_ALL": 1899,
            "NOISY_ALL": 1545,
            "REPLAY_PUBLIC": 500,
            "REPLAY_MASKED": 300,
            "SYNTH": 5000,
        }
        self.pins = {n: n for n in self.arm["datasets"]}
        self.config = {"arm": self.arm, "pool_pins": self.pins, "planned_updates": 3108}
        self.position = {"epoch": 0, "cursor": 3216, "sources_seen": 3216}

    def test_mix_caps_synth_and_preserves_replay_share_without_replacement(self):
        arm = mixed_arm(self.arm, self.sizes, 5000)
        self.assertEqual(sum(arm["datasets"].values()), 4144)
        self.assertEqual(arm["datasets"]["SYNTH"], 1243)
        self.assertEqual(arm["datasets"]["REPLAY_PUBLIC"], 450)
        self.assertEqual(arm["datasets"]["REPLAY_MASKED"], 250)
        pools = {
            n: [{"id": n + str(i), "parent_id": n + str(i)} for i in range(size)]
            for n, size in self.sizes.items()
        }
        epoch = epoch_rows(arm, pools, 0, set())
        self.assertEqual(len({(r["dataset"], r["id"]) for r in epoch}), 4144)
        self.assertEqual(epoch, epoch_rows(arm, pools, 0, set()))
        self.assertEqual(
            mixed_arm(self.arm, self.sizes, 1000)["datasets"]["SYNTH"], 1000
        )

    def test_transition_keeps_optimizer_attempts_and_cosine_and_parent_immutable(self):
        before = copy.deepcopy(self.config)
        config = configure_synth(
            self.config,
            self.sizes,
            {**self.pins, "NOISY_ALL": "wpm", "SYNTH": "synth"},
            self.position,
            ["b01"],
        )
        saved = {
            **self.position,
            "fingerprint": fingerprint(self.arm, self.pins),
            "updates": 800,
            "attempted_updates": 804,
            "skips": 4,
        }
        result = resumed_state(config, saved)
        self.assertEqual(self.config, before)
        self.assertEqual(
            (result["updates"], result["attempted_updates"], result["skips"]),
            (800, 804, 4),
        )
        self.assertEqual((result["cursor"], result["sources_seen"]), (0, 3216))
        self.assertEqual(config["planned_updates"], 3108)
        self.assertEqual(config["public_checkpoint_sources"], [4656])
        self.assertEqual(batch_positions(719, 4144, 4, 719, 720), [719])
        for key in ("planned_updates",):
            broken = copy.deepcopy(config)
            broken[key] += 1
            with self.assertRaises(ValueError):
                resumed_state(broken, saved)
        broken = copy.deepcopy(saved)
        broken["cursor"] += 1
        with self.assertRaises(ValueError):
            resumed_state(config, broken)

    def test_public_1440_is_retained_and_synth_probe_is_queued(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            atomic_json(work / "latest.json", {"checkpoint": "c00005000"})
            for name in ("c00004656", "c00005000"):
                atomic_json(
                    work / "checkpoints" / name / "training.json", {"epoch_end": False}
                )
                atomic_json(
                    work / "evaluation" / name / "H20.summary.json",
                    {
                        "value": 80 if name.endswith("5000") else 60,
                        "sources_seen": int(name[1:]),
                    },
                )
                atomic_json(
                    work / "evaluation-queue" / (name + ".json"),
                    {
                        "panels": ["H20", "SYNTH_HOLD"],
                        "public_requested": name.endswith("4656"),
                    },
                )
            self.assertIn("c00004656", retained_checkpoints(work))
            self.assertEqual(pending_panels(work)[0], ("c00004656", "SYNTH_HOLD"))


class SyntheticHoldTests(unittest.TestCase):
    def test_probe_replays_history_once_and_keeps_gold_out_of_visible_input(self):
        class Runtime:
            state_hash = staticmethod(lambda value: json.dumps(value, sort_keys=True))

            class Session:
                def __init__(self, sid, state, catalog):
                    self.state = {k: v for k, v in state.items() if k != "_meta"}

                def call(self, name, args):
                    self.state["value"] += args["amount"]
                    return {"ok": True}

                def get_state(self):
                    return self.state

                def get_state_hash(self):
                    return Runtime.state_hash(self.state)

        fixture = {
            "id": "invented",
            "environment": {
                "value": 0,
                "_meta": {"tools": ["example.add"], "current_time": "fixture"},
            },
            "context": {},
            "history": [
                {
                    "role": "assistant",
                    "tool_calls": [{"name": "example.add", "arguments": {"amount": 1}}],
                }
            ],
            "audio_text": "invented request",
            "label": {
                "tool_calls": [{"name": "example.add", "arguments": {"amount": 2}}],
                "final_state": {"value": 3},
            },
            "state_hash_final": Runtime.state_hash({"value": 3}),
        }
        with tempfile.TemporaryDirectory() as temporary:
            runtime_path = Path(temporary) / "runtime"
            runtime_path.mkdir()
            (runtime_path / "__init__.py").write_text("# test runtime")
            rows = [
                {"id": f"invented{i}", "validation_row": fixture} for i in range(100)
            ]
            assets = hold_assets(rows, {}, Runtime, runtime_path)
            visible = [
                json.loads(line)
                for line in assets["synth-hold/gold.jsonl"].splitlines()
            ]
            self.assertEqual(
                set(visible[0]), {"id", "context", "history", "audio_text"}
            )
            self.assertEqual(
                json.loads(
                    assets[
                        "synth-hold/data/train/train_environment/invented0/state.json"
                    ]
                ),
                {"value": 1, "_meta": fixture["environment"]["_meta"]},
            )
            for name, payload in assets.items():
                target = Path(temporary) / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(payload)
            from v22_jobs import digest

            config = {
                "synth_hold_bundle": str(Path(temporary) / "synth-hold"),
                "synth_hold_manifest_sha256": digest(
                    assets["synth-hold/manifest.json"]
                ),
            }
            self.assertEqual(len(evaluation_inputs(config)[1]), 100)
            (Path(temporary) / "synth-hold/gold.jsonl").write_bytes(
                encoded({**visible[0], "label": fixture["label"]})
            )
            with self.assertRaises(ValueError):
                evaluation_inputs(config)


if __name__ == "__main__":
    unittest.main()
