import json
import re
import tempfile
import unittest
from pathlib import Path

from v22_jobs import seal
from v26a_kaggle import LIGHT, OWNED, push, require_account, sealed

from lifemate.run_io import atomic_json


class V26OperationTests(unittest.TestCase):
    def test_v27_explicit_ownership_keeps_excluded_account_and_legacy_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for number in list(range(1, 13)) + list(range(14, 22)):
                require_account(root, f"acc{number}", "V27")
            for account in ("acc13", "acc22", "foreign"):
                with self.assertRaises(ValueError):
                    require_account(root, account, "V27")
            with self.assertRaises(ValueError):
                require_account(root, "acc14")
            with self.assertRaises(ValueError):
                require_account(root, "acc14", "V28")

    def test_account_loan_and_other_lanes_are_not_implicitly_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "outputs/handoff/v22/D2A.json"
            path.parent.mkdir(parents=True)
            path.write_text('{"released": ["acc5"]}')
            require_account(root, "acc5")
            require_account(root, "acc15")
            for name in ["acc1", "acc4", "acc7", "acc13", "acc20"]:
                with self.assertRaises(ValueError):
                    require_account(root, name)

    def test_sealed_inference_rejects_changed_payload_and_notebook(self):
        with tempfile.TemporaryDirectory() as tmp:
            launch = Path(tmp) / "v26a-fixture" / "launch"
            plan = {
                "job": "v26a-fixture",
                "authorization": "USER-APPROVED v26-A A3",
                "training": False,
                "hard_wall_seconds": 5400,
                "files": {},
                "pins": {},
            }
            pre = seal(plan, b"# Synthetic worker", launch)
            pre.update(panel="A152", passed=True)
            atomic_json(launch / "cpu-preflight.json", pre)
            self.assertEqual(sealed(launch)[0], plan)
            (launch / "input/v22-worker.py").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                sealed(launch)
            (launch / "input/v22-worker.py").write_bytes(b"# Synthetic worker")
            modified = json.loads((launch / "plan.local.json").read_text())
            modified["training"] = True
            atomic_json(launch / "plan.local.json", modified)
            with self.assertRaises(ValueError):
                sealed(launch)

    def test_acc1_return_requires_current_explicit_release_after_s1_seal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "outputs/handoff/v22/B2A.json"
            release = {"account": "acc1", "status": "RETURNED_TO_A"}
            atomic_json(path, {"released_to_A": [release]})
            with self.assertRaises(ValueError):
                require_account(root, "acc1")
            release["sealed_s1_sha256"] = "a" * 64
            atomic_json(path, {"released_to_A": [release]})
            require_account(root, "acc1")
            for replacement in (
                {**release, "status": "LOANED_TO_B"},
                {**release, "account": "acc18"},
                {**release, "sealed_s1_sha256": "invalid"},
            ):
                atomic_json(path, {"released_to_A": [replacement]})
                with self.assertRaises(ValueError):
                    require_account(root, "acc1")

    def test_collector_and_accounts_are_bounded(self):
        self.assertEqual(
            OWNED,
            {
                "acc1",
                "acc2",
                "acc3",
                "acc8",
                "acc10",
                "acc11",
                "acc12",
                "acc15",
                "acc21",
                "acc5",
                "acc7",
                "acc9",
            },
        )
        for name in (
            "p0/A152.jsonl",
            "p1/A152.traces.jsonl",
            "p0/public.run.json",
            "wall-result.json",
            "p1/public.log",
        ):
            self.assertTrue(re.fullmatch(LIGHT, name), name)
        for name in (
            "adapter_model.safetensors",
            "fit/optimizer.pt",
            "p0/scoring.jsonl",
            "../p0/public.jsonl",
            "public-input/data/state.json",
        ):
            self.assertFalse(re.fullmatch(LIGHT, name), name)

    def test_push_rechecks_return_before_claim_or_remote_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "outputs/handoff/v22/B2A.json"
            atomic_json(
                path,
                {
                    "released_to_A": [
                        {
                            "account": "acc1",
                            "status": "RETURNED_TO_A",
                            "sealed_s1_sha256": "a" * 64,
                        }
                    ]
                },
            )
            require_account(root, "acc1")
            atomic_json(path, {"released_to_A": []})
            with self.assertRaisesRegex(ValueError, "B has not returned"):
                push(
                    root,
                    "acc1",
                    None,
                    None,
                    None,
                    None,
                    {},
                    {},
                    root / "launch",
                    {},
                    None,
                )
            self.assertFalse((root / "outputs/handoff/kaggle-claims.json").exists())


if __name__ == "__main__":
    unittest.main()
