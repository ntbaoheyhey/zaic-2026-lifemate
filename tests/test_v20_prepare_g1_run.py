import base64
import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v20_prepare_g1_run import prepare


class G1RunTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.pilot = self.root / "pilot"
        self.manifest = self.root / "manifest"
        for p in (self.pilot, self.manifest, self.root / "scripts"):
            p.mkdir()
        for name in ("v20_train_core.py", "v20_g0_cuda.py", "v20_g0_worker.py"):
            (self.root / "scripts" / name).write_text("# tested fixture\n")
        encoded = lambda value: base64.b64encode(json.dumps(value).encode()).decode()
        self.plan = {
            "job": "v20-g0-b-03",
            "model": {"base_model": "pinned-base"},
            "template_sha256": "template",
            "packages": {"transformers": "pinned"},
            "files": {
                "bundle/config.json": encoded(
                    {"variant": "G0-B", "controller": {"timeout": 30}}
                ),
                "bundle/evaluation/data.json": encoded(
                    {"do_not_copy": "heldout-visible-input"}
                ),
                "src/example.py": base64.b64encode(b"# approved source\n").decode(),
            },
        }
        (self.pilot / "plan.local.json").write_text(json.dumps(self.plan))
        self.verdict = {
            "job": self.plan["job"],
            "plan_sha256": hashlib.sha256(
                (self.pilot / "plan.local.json").read_bytes()
            ).hexdigest(),
            "status": "PASS",
            "teacher_forced": {
                "complete_sources": True,
                "exact_action_percent": 95,
                "unexported_debug": "private",
            },
            "panels": {
                "train100": {"complete": True, "score": 85, "details": "local-labels"}
            },
        }
        self.projection = {
            "job": self.plan["job"],
            "arm": "G0-B",
            "projected_train_seconds": {"2": 26000, "3": 39000},
        }
        messages = b'{"id":"gold","parent_id":"clean"}\n{"id":"synthetic"}\n'
        (self.manifest / "messages.jsonl").write_bytes(messages)
        (self.manifest / "manifest.json").write_text(
            json.dumps(
                {
                    "sources": 2,
                    "messages_sha256": hashlib.sha256(messages).hexdigest(),
                    "excluded_ancestry": ["heldout"],
                }
            )
        )
        (self.manifest / "report.json").write_text(
            json.dumps(
                {
                    "render_pass": True,
                    "templates": {"G0-B": {"chat_template_sha256": "template"}},
                }
            )
        )

    def prepare(self, name="g1-b-01", **options):
        return prepare(
            self.root,
            self.pilot,
            self.verdict,
            self.projection,
            self.manifest,
            self.root / name,
            **options,
        )

    def test_smaller_quota_preserves_complete_epochs_and_actual_process_cap(self):
        result = self.prepare(hard_wall_seconds=32400)
        self.assertEqual(result["epochs"], 2)
        self.assertEqual(result["estimate_hours"], 9)
        self.assertEqual(result["training_seconds"], 28800)
        self.assertEqual(result["setup_reserve_seconds"], 3600)
        plan = json.loads((self.root / "g1-b-01/input/g1-plan.json").read_text())
        config = json.loads(base64.b64decode(plan["files"]["bundle/config.json"]))
        self.assertEqual(config["source_ids"], ["gold", "synthetic"])
        self.assertEqual(config["hard_wall_seconds"], 32400)
        self.assertEqual(plan["hard_wall_seconds"], 32400)
        self.assertEqual(plan["training_seconds"], 28800)
        notebook = json.loads((self.root / "g1-b-01/kernel/notebook.ipynb").read_text())
        source = "".join(notebook["cells"][0]["source"])
        self.assertIn("32360-(time.monotonic()-started)", source)
        self.assertIn("'hard_budget_seconds':32400", source)
        self.assertNotIn("43160", source)

    def test_small_cap_cannot_buy_partial_coverage_or_bypass_g0(self):
        for cap in (True, 3600, 43201, float("inf")):
            with self.assertRaisesRegex(ValueError, "G1 cap"):
                self.prepare(hard_wall_seconds=cap)
            self.assertFalse((self.root / "g1-b-01").exists())
        with self.assertRaisesRegex(ValueError, "capped budget"):
            self.prepare(hard_wall_seconds=29000)
        self.assertFalse((self.root / "g1-b-01").exists())
        self.verdict["teacher_forced"]["exact_action_percent"] = 94.9
        with self.assertRaisesRegex(ValueError, "G0 pass"):
            self.prepare(hard_wall_seconds=32400)
        self.assertFalse((self.root / "g1-b-01").exists())

    def test_full_input_and_epoch_choice_preserve_privacy_and_binding(self):
        result = self.prepare()
        self.assertEqual(result["epochs"], 3)
        self.assertFalse(result["g1_gate_passed"])
        plan_bytes = (self.root / "g1-b-01/input/g1-plan.json").read_bytes()
        self.assertEqual(hashlib.sha256(plan_bytes).hexdigest(), result["plan_sha256"])
        plan = json.loads(plan_bytes)
        self.assertNotIn("bundle/evaluation/data.json", plan["files"])
        config = json.loads(base64.b64decode(plan["files"]["bundle/config.json"]))
        self.assertEqual(config["source_ids"], ["gold", "synthetic"])
        self.assertNotIn("local-labels", json.dumps(config))
        self.assertNotIn("unexported_debug", json.dumps(config))
        for name, encoded in plan["files"].items():
            self.assertEqual(
                hashlib.sha256(base64.b64decode(encoded)).hexdigest(),
                plan["pins"][name],
            )
        with self.assertRaisesRegex(ValueError, "overwrite"):
            self.prepare()

    def test_failed_gate_changed_inputs_and_overbudget_never_create_output(self):
        good_verdict = copy.deepcopy(self.verdict)
        self.verdict["status"] = "INCOMPLETE"
        with self.assertRaisesRegex(ValueError, "G0 pass"):
            self.prepare()
        self.assertFalse((self.root / "g1-b-01").exists())
        self.verdict = good_verdict
        self.projection["projected_train_seconds"] = {"2": 39601, "3": 45000}
        with self.assertRaisesRegex(ValueError, "11-hour"):
            self.prepare()
        self.projection["projected_train_seconds"] = {"2": 30000, "3": 45000}
        self.assertEqual(self.prepare("two-epochs")["epochs"], 2)
        with (self.manifest / "messages.jsonl").open("ab") as stream:
            stream.write(b'{"id":"heldout"}\n')
        with self.assertRaisesRegex(ValueError, "messages changed"):
            self.prepare()

    def change_pilot(self, **changes):
        config = json.loads(base64.b64decode(self.plan["files"]["bundle/config.json"]))
        config.update(changes)
        self.plan["files"]["bundle/config.json"] = base64.b64encode(
            json.dumps(config).encode()
        ).decode()
        raw = json.dumps(self.plan).encode()
        (self.pilot / "plan.local.json").write_bytes(raw)
        self.verdict["plan_sha256"] = hashlib.sha256(raw).hexdigest()

    def test_two_replicas_preserve_measured_recipe_and_epoch_coverage(self):
        self.change_pilot(parallelism="ddp2")
        (self.root / "scripts/v20_ddp_cuda.py").write_text("# two-replica fixture\n")
        with self.assertRaisesRegex(ValueError, "pilot parallelism"):
            self.prepare()
        self.projection["parallelism"] = "ddp2"
        result = self.prepare()
        self.assertEqual(result["global_batch_size"], 2)
        plan = json.loads((self.root / "g1-b-01/input/g1-plan.json").read_text())
        config = json.loads(base64.b64decode(plan["files"]["bundle/config.json"]))
        self.assertEqual(config["parallelism"], "ddp2")
        self.assertEqual(config["source_ids"], ["gold", "synthetic"])
        self.assertEqual(config["epochs"], 3)
        self.assertIn("scripts/v20_ddp_cuda.py", plan["files"])
        self.assertNotIn("bundle/evaluation/data.json", plan["files"])

    def test_changed_objective_or_template_cannot_silently_revert(self):
        for changes in ({"supervision": "current"}, {"compact_json": True}):
            self.change_pilot(supervision="all", compact_json=False)
            self.change_pilot(**changes)
            with self.assertRaisesRegex(ValueError, "explicit G1 support"):
                self.prepare()
            self.assertFalse((self.root / "g1-b-01").exists())


if __name__ == "__main__":
    unittest.main()
