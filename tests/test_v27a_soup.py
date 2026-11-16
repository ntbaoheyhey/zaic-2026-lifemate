import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v26a_training_plan import sha
from v27a_soup import checked_soup, combine


class G1SoupTests(unittest.TestCase):
    def spec(self, job):
        return {"job": job, "base_sha256": {"model": "base"},
                "asr_sha256": {"model": "asr"}, "evaluation_manifest_sha256": "panel",
                "controller": {"date_table": True}, "alpha": 1.0,
                "inference_transform": "untied-merge-cache-i10"}

    def test_combine_rejects_other_asr_flags_panel_and_repeated_checkpoint(self):
        first, second = self.spec("a"), self.spec("b")
        self.assertEqual(combine(first, second)["soup"]["coefficients"], [0.5, 0.5])
        for name, value in (("asr_sha256", {}), ("controller", {}),
                            ("evaluation_manifest_sha256", "different"), ("alpha", .5),
                            ("job", "a")):
            with self.subTest(name=name), self.assertRaises(ValueError):
                combine(first, {**second, name: value})

    def fixture(self, root):
        records, plans = [], {}
        for letter in "ab":
            checkpoint = {"job": "train-" + letter, "mode": "continuation", "sources_seen": 2600}
            public = {"job": "public-" + letter, "g1_checkpoint": checkpoint,
                      "files": {"spec.json": base64.b64encode(json.dumps(self.spec("train-" + letter)).encode()).decode(),
                                "source.py": base64.b64encode(b"unchanged").decode()},
                      "model": "qwen", "packages": {}, "g1_review": {},
                      "controller_freeze_sha256": "freeze", "v26_flags": {"date_table": True}}
            launch = root / "outputs/kaggle" / public["job"] / "launch"
            launch.mkdir(parents=True)
            (launch / "plan.local.json").write_text(json.dumps(public))
            check = root / (letter + ".json")
            check.write_text(json.dumps({"verdict": "GO", "binding": checkpoint}))
            records.append({"job": public["job"], "plan_sha256": sha(launch / "plan.local.json"),
                            "checker": check.name, "checker_sha256": sha(check)})
            plans[public["job"]] = public
            plans[checkpoint["job"]] = {"init_spec": {"job": "same-F4", "adapter_sha256": "same"}}
        plan = copy.deepcopy(plans["public-a"])
        plan["job"] = "soup-ab"
        plan["g1_soup"] = {"parents": records}
        plan["files"]["spec.json"] = base64.b64encode(json.dumps(combine(self.spec("train-a"), self.spec("train-b"))).encode()).decode()
        return plan, plans

    def test_rechecks_both_go_records_initializers_and_exact_spec(self):
        for mutation in (None, "init", "go", "weight", "source", "plan-pin"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                plan, plans = self.fixture(root)
                if mutation == "init":
                    plans["train-b"]["init_spec"]["job"] = "other-F5"
                elif mutation == "go":
                    (root / "b.json").write_text('{"verdict":"NO-GO"}')
                elif mutation == "weight":
                    altered = combine(self.spec("train-a"), self.spec("wrong-b"))
                    plan["files"]["spec.json"] = base64.b64encode(json.dumps(altered).encode()).decode()
                elif mutation == "source":
                    plan["files"]["source.py"] = base64.b64encode(b"changed").decode()
                elif mutation == "plan-pin":
                    plan["g1_soup"]["parents"][1]["plan_sha256"] = "changed"
                def sealed(path, stored=plans):
                    return stored[Path(path).parent.name], {"panel": "public"}, {}
                with patch("v26a_kaggle.sealed", side_effect=sealed), patch("v26a_kaggle.current_review"), patch("v22_assets.expand_assets", side_effect=lambda p, _: p):
                    if mutation is None:
                        self.assertEqual(checked_soup(root, plan)[1]["job"], "train-b")
                    else:
                        with self.assertRaises(ValueError):
                            checked_soup(root, plan)

    def test_only_authorized_g1d_first_final_pair_uses_pilot_checkpoint(self):
        for mutation in (None, "reverse", "arm", "count", "gate", "gate-job", "gate-count", "final-count"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                plan, plans = self.fixture(root)
                first = plans["public-a"]["g1_checkpoint"]
                final = plans["public-b"]["g1_checkpoint"]
                first.update(arm="G1d", mode="pilot", sources_seen=360,
                             pilot_gate={"verdict": "PASS", "job": "train-a", "sources_seen": 360})
                final.update(arm="G1d")
                if mutation == "arm":
                    first["arm"] = "G1a"
                elif mutation == "count":
                    first["sources_seen"] = 284
                elif mutation == "gate":
                    first["pilot_gate"]["verdict"] = "FAIL"
                elif mutation == "gate-job":
                    first["pilot_gate"]["job"] = "different"
                elif mutation == "gate-count":
                    first["pilot_gate"]["sources_seen"] = 284
                elif mutation == "final-count":
                    final["sources_seen"] = 2520
                plan["g1_checkpoint"] = copy.deepcopy(first)
                for letter, checkpoint in (("a", first), ("b", final)):
                    public = plans["public-" + letter]
                    path = root / "outputs/kaggle" / public["job"] / "launch/plan.local.json"
                    path.write_text(json.dumps(public))
                    check = root / (letter + ".json")
                    check.write_text(json.dumps({"verdict": "GO", "binding": checkpoint}))
                    record = plan["g1_soup"]["parents"][0 if letter == "a" else 1]
                    record.update(plan_sha256=sha(path), checker_sha256=sha(check))
                if mutation == "reverse":
                    plan["g1_soup"]["parents"].reverse()
                    plan["g1_checkpoint"] = copy.deepcopy(final)
                    plan["files"]["spec.json"] = base64.b64encode(json.dumps(combine(self.spec("train-b"), self.spec("train-a"))).encode()).decode()
                def sealed(path, stored=plans):
                    return stored[Path(path).parent.name], {"panel": "public"}, {}
                with patch("v26a_kaggle.sealed", side_effect=sealed), patch("v26a_kaggle.current_review"), patch("v22_assets.expand_assets", side_effect=lambda p, _: p):
                    if mutation in (None, "reverse"):
                        self.assertEqual(checked_soup(root, plan)[1]["job"], "train-a" if mutation == "reverse" else "train-b")
                    else:
                        with self.assertRaises(ValueError):
                            checked_soup(root, plan)


if __name__ == "__main__":
    unittest.main()
