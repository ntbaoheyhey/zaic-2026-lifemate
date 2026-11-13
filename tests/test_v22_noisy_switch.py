import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path

from v22_assets import expand_assets, externalize
from v22_jobs import digest
from v22_noisy_switch import refresh_noisy_pools
from v22_resume import locate_resume
from v22_training import fingerprint, resumed_state, sha, training_epoch_rows

from lifemate.run_io import atomic_json


def encoded(rows):
    return ("\n".join(json.dumps(row) for row in rows) + "\n").encode()


class NoisySwitchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.pools = {
            "GOLD_DEV": [
                {"id": "train_" + x, "parent_id": "train_" + x} for x in "abcde"
            ],
            "NOISY_DEV": [
                {
                    "id": "train_" + x + ":noisy",
                    "parent_id": "train_" + x,
                    "input_ids": [1],
                }
                for x in "abcd"
            ],
        }
        payloads = {"pools/" + k + ".jsonl": encoded(v) for k, v in self.pools.items()}
        payloads["scripts/v22_worker.py"] = b"pass\n"
        arm = {
            "datasets": {"GOLD_DEV": "all", "NOISY_DEV": "all"},
            "seed": 2,
            "final_all_data": False,
            "epochs": 3,
            "gradient_accumulation": 4,
        }
        self.plan = {
            "config": {
                "arm": arm,
                "excluded_ancestry": ["heldout"],
                "pools": {k: "pools/" + k + ".jsonl" for k in self.pools},
                "pool_pins": {k: digest(encoded(v)) for k, v in self.pools.items()},
                "planned_updates": 800,
            },
            "files": {k: base64.b64encode(v).decode() for k, v in payloads.items()},
            "pins": {k: digest(v) for k, v in payloads.items()},
        }
        rows = training_epoch_rows(self.plan["config"], self.pools, 1)
        noise_positions = [i for i, r in enumerate(rows) if r["dataset"] == "NOISY_DEV"]
        cursor = noise_positions[1] + 1
        self.position = {"epoch": 1, "cursor": cursor, "sources_seen": 100 + cursor}
        self.plan["resume"] = {"next_position": self.position}
        self.old_rows = rows
        self.removed = {rows[noise_positions[0]]["id"], rows[noise_positions[-1]]["id"]}
        self.new_rows = [
            {**r, "input_ids": [2]}
            for r in self.pools["NOISY_DEV"]
            if r["id"] not in self.removed
        ] + [{"id": "train_e:noisy", "parent_id": "train_e", "input_ids": [2]}]

    def switch(self, plan=None, assets=None):
        return refresh_noisy_pools(
            plan or self.plan,
            {"NOISY_DEV": encoded(self.new_rows)},
            assets,
            provenance={"name": "W-PM-crossfit"},
        )

    def test_switch_drops_only_missing_views_and_does_not_repeat_consumed_sources(self):
        old = copy.deepcopy(self.plan)
        following = self.switch()
        config = following["config"]
        pools = {**self.pools, "NOISY_DEV": self.new_rows}
        rows = training_epoch_rows(config, pools, 1)
        saved = {
            "fingerprint": fingerprint(
                old["config"]["arm"], old["config"]["pool_pins"]
            ),
            **self.position,
            "updates": 41,
            "attempted_updates": 42,
            "skips": 1,
            "training_seconds": 7000,
        }
        state = resumed_state(config, saved)
        self.assertEqual(state["cursor"], self.position["cursor"] - 1)
        for key in saved.keys() - {"fingerprint", "cursor"}:
            self.assertEqual(state[key], saved[key])
        consumed = {
            (r["dataset"], r["id"]) for r in self.old_rows[: self.position["cursor"]]
        }
        remaining = {(r["dataset"], r["id"]) for r in rows[state["cursor"] :]}
        self.assertFalse(consumed & remaining)
        self.assertIn(("NOISY_DEV", "train_e:noisy"), remaining)
        self.assertFalse(self.removed & {r["id"] for r in rows})
        self.assertEqual(config["planned_updates"], 800)
        self.assertEqual(config["arm"], old["config"]["arm"])
        self.assertEqual(
            following["files"]["pools/GOLD_DEV.jsonl"],
            old["files"]["pools/GOLD_DEV.jsonl"],
        )
        self.assertEqual(self.plan, old)
        # The same segment or its next continuation cannot apply the remapping twice.
        self.assertEqual(resumed_state(config, state), state)
        self.assertEqual(self.switch(following), following)
        normal = copy.deepcopy(config)
        normal.pop("epoch_order_override")
        self.assertEqual(
            training_epoch_rows(config, pools, 2), training_epoch_rows(normal, pools, 2)
        )

    def test_shared_inputs_and_old_optimizer_receipt_remain_verifiable(self):
        assets = self.root / "assets"
        original = externalize(self.plan, assets)
        following = self.switch(original, assets)
        expanded = expand_assets(following, assets)
        self.assertEqual(
            json.loads(
                base64.b64decode(
                    expanded["files"]["pools/NOISY_DEV.jsonl"]
                ).splitlines()[0]
            )["input_ids"],
            [2],
        )
        checkpoint = self.root / "parent"
        checkpoint.mkdir()
        (checkpoint / "optimizer.pt").write_bytes(b"retained optimizer and RNG tensors")
        receipt = {
            "fingerprint": fingerprint(
                self.plan["config"]["arm"], self.plan["config"]["pool_pins"]
            ),
            "next_position": self.position,
            "files_sha256": {"optimizer.pt": sha(checkpoint / "optimizer.pt")},
        }
        atomic_json(checkpoint / "resume-receipt.json", receipt)
        contract = {
            "next_position": self.position,
            "receipt_sha256": sha(checkpoint / "resume-receipt.json"),
        }
        self.assertEqual(
            locate_resume(self.root, contract, following["config"]),
            checkpoint.resolve(),
        )
        (checkpoint / "optimizer.pt").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            locate_resume(self.root, contract, following["config"])

    def test_fresh_arm_uses_new_pools_without_inventing_resume(self):
        fresh = copy.deepcopy(self.plan)
        fresh.pop("resume")
        following = self.switch(fresh)
        self.assertNotIn("resume", following)
        self.assertNotIn("noisy_pool_transition", following["config"])

    def test_declared_seed_preserves_consumed_sources_and_optimizer_progress(self):
        following = refresh_noisy_pools(
            self.plan, {"NOISY_DEV": encoded(self.new_rows)}, seed=3
        )
        config = following["config"]
        saved = {
            **self.position,
            "fingerprint": fingerprint(
                self.plan["config"]["arm"], self.plan["config"]["pool_pins"]
            ),
            "updates": 42,
        }
        state = resumed_state(config, saved)
        self.assertEqual(config["arm"]["seed"], 3)
        self.assertEqual(state["updates"], 42)
        self.assertEqual(state["sources_seen"], saved["sources_seen"])
        self.assertEqual(config["planned_updates"], 800)
        pools = {**self.pools, "NOISY_DEV": self.new_rows}
        rows = training_epoch_rows(config, pools, state["epoch"])
        consumed = {
            (r["dataset"], r["id"]) for r in self.old_rows[: self.position["cursor"]]
        }
        self.assertFalse(
            consumed & {(r["dataset"], r["id"]) for r in rows[state["cursor"] :]}
        )
        self.assertEqual(resumed_state(config, state), state)
        normal = copy.deepcopy(config)
        normal.pop("epoch_order_override")
        self.assertEqual(
            training_epoch_rows(config, pools, 2), training_epoch_rows(normal, pools, 2)
        )
        changed = copy.deepcopy(config)
        changed["arm"]["gradient_accumulation"] = 2
        changed["noisy_pool_transition"]["to_fingerprint"] = fingerprint(
            changed["arm"], changed["pool_pins"]
        )
        with self.assertRaises(ValueError):
            resumed_state(changed, saved)

    def test_undeclared_changes_and_heldout_or_test_ancestry_are_rejected(self):
        with self.assertRaises(ValueError):
            refresh_noisy_pools(self.plan, {"GOLD_DEV": b"{}\n"})
        for parent in ("heldout", "public_test_001"):
            bad = [{"id": "new:noisy", "parent_id": parent}]
            with self.assertRaises(ValueError):
                refresh_noisy_pools(self.plan, {"NOISY_DEV": encoded(bad)})
        following = self.switch()
        state = {**self.position, "fingerprint": "unrelated"}
        with self.assertRaises(ValueError):
            resumed_state(following["config"], state)
        state["fingerprint"] = following["config"]["noisy_pool_transition"][
            "from_fingerprint"
        ]
        state["cursor"] += 1
        with self.assertRaises(ValueError):
            resumed_state(following["config"], state)


if __name__ == "__main__":
    unittest.main()
