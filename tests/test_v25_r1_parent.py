import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from v22_training import fingerprint, sha
from v25_launch import dependencies
from v25_parent_eval import current_parent_spec
from v25_r1_parent import selected_parent, verify_selection
from v25_score_training import measurement_contract


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


class SelectedR1ParentTests(unittest.TestCase):
    def fixture(self, repo):
        job = "v22a-fixture-parent"
        root = repo / "outputs/kaggle" / job
        collected = root / "collected"
        prefix = "fit/checkpoints/c00003000/"
        arm = {"final_all_data": True, "seed": 2026}
        pools = {"GOLD_ALL": "fixture-pool"}
        base = {"config.json": "fixture-base"}
        adapter = {"adapter_model.safetensors": "fixture-adapter"}
        state = {
            "fingerprint": fingerprint(arm, pools),
            "epoch": 1,
            "cursor": 100,
            "sources_seen": 3000,
            "attempted_updates": 750,
            "updates": 748,
            "skips": 2,
            "nonfinite_loss": False,
        }
        write(
            root / "launch/plan.local.json",
            {
                "job": job,
                "config": {
                    "arm": arm,
                    "pool_pins": pools,
                    "evaluation_spec": {"base_sha256": base},
                },
            },
        )
        write(
            collected / prefix / "training.json",
            {"state": state, "adapter_sha256": adapter, "final_all_data": True},
        )
        write(
            collected / prefix / "input-provenance.json",
            {"job": job, "arm": arm, "pool_pins": pools, "base_pins": base},
        )
        write(
            collected / prefix / "resume-receipt.json",
            {
                "fingerprint": state["fingerprint"],
                "next_position": {
                    key: state[key] for key in ("epoch", "cursor", "sources_seen")
                },
                "files_sha256": {
                    **{
                        name: sha(collected / prefix / name)
                        for name in ("training.json", "input-provenance.json")
                    },
                    "optimizer.pt": "fixture-optimizer-remote-only",
                    "adapter/adapter_model.safetensors": adapter[
                        "adapter_model.safetensors"
                    ],
                },
            },
        )
        write(
            collected / "fit/input-provenance.json",
            {"job": job, "arm": arm, "pool_pins": pools, "base_pins": base},
        )
        write(
            collected / "collection.json",
            {
                "job": job,
                "remote_status": "COMPLETE",
                "weights_downloaded": False,
                "files_sha256": {
                    "fit/input-provenance.json": sha(
                        collected / "fit/input-provenance.json"
                    ),
                    **{
                        prefix + path.name: sha(path)
                        for path in (collected / prefix).iterdir()
                    },
                },
            },
        )
        claim = {
            "job": job,
            "session": "V25A",
            "status": "done",
            "kernel_slug": "fixture/zaic26-" + job,
            "notebook_version": 2,
        }
        write(repo / "outputs/handoff/kaggle-claims.json", {"claims": [claim]})
        top = {
            "source_job": job,
            "source_type": "private_kernel_output",
            "sources_seen": 3000,
            "checkpoint": "F4-c3000",
            "notebook_version": 2,
            "kernel_slug": claim["kernel_slug"],
            "alpha": 1,
            "tool_cards": False,
            "public_score": 54,
            "exact_state_path": prefix.rstrip("/"),
            "collection_sha256": sha(collected / "collection.json"),
            "training_sha256": sha(collected / prefix / "training.json"),
            "resume_receipt_sha256": sha(collected / prefix / "resume-receipt.json"),
            "adapter_sha256": adapter,
            "base_sha256": base,
        }
        write(repo / "outputs/handoff/v22/A2D.json", {"top_llm": top})
        return top, collected

    def selection_plan(self, repo):
        _, _, resume, source, selection = selected_parent(repo)
        plan = {
            "authorization": "USER-APPROVED v25-D R1",
            "segment_kind": "pilot",
            "resume": resume,
            "parent_checkpoint": selection["checkpoint"],
        }
        pre = {
            "r1_parent_selection": selection,
            "required_private_datasets": [],
            "required_private_kernels": [source],
        }
        return plan, pre

    def test_selected_parent_preserves_all_exact_state_without_tensor_downloads(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            self.fixture(repo)
            _, state, resume, source, selection = selected_parent(repo)
            self.assertEqual(state["updates"], 748)
            self.assertEqual(state["attempted_updates"], 750)
            self.assertEqual(state["skips"], 2)
            self.assertEqual(resume["next_position"]["sources_seen"], 3000)
            self.assertEqual(source["notebook_version"], 2)
            self.assertEqual(selection["checkpoint"], "F4-c3000")
            self.assertFalse(list(repo.rglob("*.safetensors")))
            self.assertFalse(list(repo.rglob("*.pt")))

    def test_current_parent_control_keeps_D_panels_and_rejects_stale_or_cards_plan(
        self,
    ):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            top, collected = self.fixture(repo)
            config = {
                "evaluation_spec": {
                    "base_sha256": top["base_sha256"],
                    "asr_sha256": {"model.safetensors": "D-ASR-pin"},
                    "evaluation_manifest_sha256": "D-panel-pin",
                    "controller": {"timeout": 50, "max_steps": 10},
                },
                "synth_hold_manifest_sha256": "D-hold-pin",
                "h20_ids": ["fixture"],
                "tool_cards": None,
            }
            contract = measurement_contract(config)
            config["fixed_fit_spec"] = current_parent_spec(
                repo, config, selected_parent(repo)
            )
            self.assertEqual(measurement_contract(config), contract)
            self.assertEqual(
                config["fixed_fit_spec"]["asr_sha256"], contract["asr_sha256"]
            )
            plan, pre = self.selection_plan(repo)
            plan.update(
                authorization="USER-APPROVED v25-D parent baseline",
                current_parent_control=True,
                training=False,
                variants=["off"],
                tool_cards=None,
                config=config,
            )
            self.assertEqual(
                verify_selection(repo, plan, pre), pre["required_private_kernels"][0]
            )
            for change in (
                {"training": True},
                {"variants": ["off", "on"]},
                {"tool_cards": {"sha256": "cards"}},
                {"config": {**config, "fixed_fit_spec": {}}},
            ):
                with self.assertRaisesRegex(ValueError, "control differs"):
                    verify_selection(repo, {**plan, **change}, pre)
            with self.assertRaisesRegex(ValueError, "selected parent changed"):
                verify_selection(repo, plan, {})
            with self.assertRaisesRegex(ValueError, "base models differ"):
                current_parent_spec(
                    repo,
                    {"evaluation_spec": {"base_sha256": {"config.json": "other"}}},
                    selected_parent(repo),
                )
            (collected / "fit/input-provenance.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "root provenance changed"):
                current_parent_spec(repo, config, selected_parent(repo))

    def test_rejects_unscored_or_changed_parent_identity(self):
        for key, value in (
            ("public_score", None),
            ("public_score", float("nan")),
            ("alpha", 0.7),
            ("tool_cards", True),
            ("notebook_version", 3),
            ("source_job", "../other"),
            ("sources_seen", 3001),
            ("collection_sha256", "changed"),
            ("training_sha256", "changed"),
            ("resume_receipt_sha256", "changed"),
            ("adapter_sha256", {"adapter_model.safetensors": "changed"}),
            ("base_sha256", {"config.json": "changed"}),
        ):
            with self.subTest(key=key, value=value), tempfile.TemporaryDirectory() as d:
                repo = Path(d)
                top, _ = self.fixture(repo)
                write(
                    repo / "outputs/handoff/v22/A2D.json",
                    {"top_llm": {**top, key: value}},
                )
                with self.assertRaises(ValueError):
                    selected_parent(repo)

    def test_changed_artifacts_and_nonterminal_claims_are_rejected(self):
        for name in ("training.json", "input-provenance.json", "resume-receipt.json"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                repo = Path(d)
                _, collected = self.fixture(repo)
                path = collected / "fit/checkpoints/c00003000" / name
                path.write_text(path.read_text() + " ")
                with self.assertRaisesRegex(ValueError, "artifact changed"):
                    selected_parent(repo)
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            self.fixture(repo)
            path = repo / "outputs/handoff/kaggle-claims.json"
            claims = json.loads(path.read_text())
            claims["claims"][0]["status"] = "running"
            write(path, claims)
            with self.assertRaisesRegex(ValueError, "terminal source"):
                selected_parent(repo)

    def test_top_change_blocks_launch_but_aggregate_score_refresh_does_not(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            top, _ = self.fixture(repo)
            plan, pre = self.selection_plan(repo)
            path = repo / "outputs/handoff/v22/A2D.json"
            write(path, {"top_llm": {**top, "public_score": 55}})
            self.assertEqual(
                verify_selection(repo, plan, pre), pre["required_private_kernels"][0]
            )
            for change in ({"resume": {}}, {"parent_checkpoint": "other"}):
                with self.assertRaisesRegex(ValueError, "selected parent changed"):
                    verify_selection(repo, {**plan, **change}, pre)
            with self.assertRaisesRegex(ValueError, "selected parent changed"):
                verify_selection(repo, plan, {})
            write(path, {"top_llm": {"checkpoint": "F5-c1646"}})
            with self.assertRaisesRegex(ValueError, "selected parent changed"):
                verify_selection(repo, plan, pre)

    def test_private_source_read_is_version_pinned_and_never_changes_A_policy(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            _, collected = self.fixture(repo)
            plan, pre = self.selection_plan(repo)
            source = pre["required_private_kernels"][0]
            api = Mock()
            api.build_kaggle_client.return_value.__enter__ = Mock()
            api.build_kaggle_client.return_value.__exit__ = Mock(return_value=False)
            api.kernels_output.return_value = (
                [collected / source["receipt_path"]],
                None,
            )
            metadata = Mock(return_value={"isPrivate": True, "currentVersionNumber": 2})
            result = dependencies(repo, api, metadata, plan, pre, repo / "launch")
            self.assertEqual(result, ([], [source["kernel_slug"]]))
            self.assertEqual(
                api.kernels_output.call_args.args[0], source["kernel_slug"] + "/2"
            )
            self.assertEqual(api.kernels_output.call_count, 1)
            for detail in (
                {"isPrivate": False},
                {"isPrivate": True, "currentVersionNumber": 3},
            ):
                metadata.return_value = detail
                with self.assertRaises(ValueError):
                    dependencies(repo, api, metadata, plan, pre, repo / "launch")
            self.assertEqual(api.kernels_output.call_count, 1)
            wrong = copy.deepcopy(pre)
            wrong["required_private_kernels"][0]["job"] = "v24a-unselected"
            with self.assertRaisesRegex(ValueError, "selected parent changed"):
                dependencies(repo, api, metadata, plan, wrong, repo / "launch")


if __name__ == "__main__":
    unittest.main()
