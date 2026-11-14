import copy
import importlib.util
import json
import tempfile
import unittest
import zlib
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

from v22_jobs import seal
from v25_launch import (
    dependencies,
    released,
    sealed,
    sha,
    share_owned,
    stage_input,
    wait_for_created_input,
)


class DLaunchTests(unittest.TestCase):
    def test_inaccessible_shared_input_copies_sealed_bytes_once_under_new_owner(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            launch, original_ref, files = self.private_input_fixture(root)
            original = {p.name: p.read_bytes() for p in launch.iterdir()}
            api = Mock()
            destination = "destination/zaic26-v25d-fixture-input"
            api.dataset_create_new.return_value.to_dict.return_value = {
                "ref": "/datasets/" + destination,
                "status": "Ok",
            }
            forbidden = RuntimeError("Private source unavailable to destination")
            forbidden.response = Mock(status_code=403)

            def read(_api, _metadata, ref, name, pin, output):
                if ref == original_ref:
                    raise forbidden
                self.assertEqual(ref, destination)
                self.assertEqual(pin, sha(files[name]))

            with (
                patch("v25_launch.read_dataset_file", side_effect=read),
                patch(
                    "v25_launch.wait_for_created_input",
                    return_value=[{"status": "ready"}],
                ),
                patch("v25_launch.share_owned") as share,
            ):
                for _ in range(2):
                    self.assertEqual(
                        stage_input(
                            api,
                            Mock(),
                            Mock(),
                            "destination",
                            {"job": "v25d-fixture"},
                            launch,
                            files,
                            root / "stage",
                        ),
                        destination,
                    )
            api.dataset_create_new.assert_called_once()
            self.assertFalse(api.dataset_create_new.call_args.kwargs["public"])
            self.assertTrue(all(c.args[4] == destination for c in share.call_args_list))
            for name, raw in original.items():
                self.assertEqual((launch / name).read_bytes(), raw)
            receipt = json.loads((launch / "input-copy.json").read_text())
            self.assertFalse(receipt["source_policy_changed"])
            self.assertTrue(receipt["private_input_read_verified"])

    def private_input_fixture(self, root):
        launch = root / "launch"
        launch.mkdir()
        ref = "original/zaic26-v25d-fixture-input"
        created = {"ref": "/datasets/" + ref, "status": "Ok"}
        sharing = {"ref": ref, "private": True, "group_editor_verified": True}
        for name, value in (
            ("dataset-create.json", created),
            ("sharing-dataset.json", sharing),
        ):
            (launch / name).write_text(json.dumps(value))
        files = {}
        for name in ("v22-plan.zlib", "v22-worker.py"):
            files[name] = root / name
            files[name].write_bytes(name.encode())
        return launch, ref, files

    def test_relocation_reuses_exact_private_input_without_upload_or_policy_edit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            launch, ref, files = self.private_input_fixture(root)
            original = {p.name: p.read_bytes() for p in launch.iterdir()}
            api = Mock()
            with patch("v25_launch.read_dataset_file") as read:
                result = stage_input(
                    api,
                    Mock(),
                    Mock(),
                    "destination",
                    {"job": "v25d-fixture"},
                    launch,
                    files,
                    root / "stage",
                )
            self.assertEqual(result, ref)
            self.assertEqual([c.args[3] for c in read.call_args_list], list(files))
            self.assertTrue(all(c.args[2] == ref for c in read.call_args_list))
            self.assertEqual(
                [c.args[4] for c in read.call_args_list],
                [sha(p) for p in files.values()],
            )
            self.assertFalse((root / "stage").exists())
            api.dataset_create_new.assert_not_called()
            api.build_kaggle_client.assert_not_called()
            for name, data in original.items():
                self.assertEqual((launch / name).read_bytes(), data)
            receipt = json.loads((launch / "input-reuse.json").read_text())
            self.assertTrue(receipt["private_input_read_verified"])
            self.assertFalse(receipt["source_policy_changed"])

    def test_relocation_rejects_wrong_resource_unshared_or_submitted_job(self):
        for fault in ("wrong_job", "failed_create", "public", "unshared", "submitted"):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                launch, _, files = self.private_input_fixture(root)
                if fault == "submitted":
                    (launch / "push-attempt.json").write_text("{}")
                else:
                    name = (
                        "dataset-create.json"
                        if fault in {"wrong_job", "failed_create"}
                        else "sharing-dataset.json"
                    )
                    value = json.loads((launch / name).read_text())
                    key, bad = {
                        "wrong_job": ("ref", "/datasets/original/zaic26-other-input"),
                        "failed_create": ("status", "Error"),
                        "public": ("private", False),
                        "unshared": ("group_editor_verified", False),
                    }[fault]
                    value[key] = bad
                    (launch / name).write_text(json.dumps(value))
                with (
                    patch("v25_launch.read_dataset_file") as read,
                    self.assertRaisesRegex(ValueError, "exact private shared input"),
                ):
                    stage_input(
                        Mock(),
                        Mock(),
                        Mock(),
                        "destination",
                        {"job": "v25d-fixture"},
                        launch,
                        files,
                        root / "stage",
                    )
                read.assert_not_called()
                self.assertFalse((launch / "input-reuse.json").exists())

    def test_relocation_requires_actual_destination_read_before_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            launch, _, files = self.private_input_fixture(root)
            with (
                patch(
                    "v25_launch.read_dataset_file",
                    side_effect=ValueError("pin changed"),
                ),
                self.assertRaisesRegex(ValueError, "pin changed"),
            ):
                stage_input(
                    Mock(),
                    Mock(),
                    Mock(),
                    "destination",
                    {"job": "v25d-fixture"},
                    launch,
                    files,
                    root / "stage",
                )
            self.assertFalse((launch / "input-reuse.json").exists())

    def test_fresh_private_status_can_propagate_without_recreating_dataset(self):
        api = Mock()
        error = RuntimeError("status not propagated")
        error.response = Mock(status_code=403)
        api.dataset_status.side_effect = [
            error,
            '{"status":"processing"}',
            '{"status":"ready"}',
        ]
        dataset = "owner/zaic26-v25d-fixture-input"
        receipt = {"ref": "/datasets/" + dataset, "status": "Ok"}
        with patch("v25_launch.time.sleep") as sleep:
            observed = wait_for_created_input(api, dataset, receipt)
        self.assertEqual(observed[0]["http_status"], 403)
        self.assertEqual(observed[-1]["status"], "ready")
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(api.dataset_status.call_count, 3)
        api.dataset_create_new.assert_not_called()

    def test_status_retry_requires_exact_creation_receipt_and_keeps_errors(self):
        api = Mock()
        dataset = "owner/zaic26-v25d-fixture-input"
        receipt = {"ref": "/datasets/" + dataset, "status": "Ok"}
        for key, value in (("ref", "/datasets/other/resource"), ("status", "Error")):
            with self.assertRaisesRegex(ValueError, "creation receipt"):
                wait_for_created_input(api, dataset, {**receipt, key: value})
        api.dataset_status.assert_not_called()
        for status in (401, 403, 500):
            with self.subTest(status=status):
                api.reset_mock()
                error = RuntimeError("permanent status error")
                error.response = Mock(status_code=status)
                api.dataset_status.side_effect = error
                with patch("v25_launch.time.sleep"), self.assertRaises(RuntimeError):
                    wait_for_created_input(api, dataset, receipt)
                self.assertEqual(
                    api.dataset_status.call_count, 20 if status == 403 else 1
                )
                api.dataset_create_new.assert_not_called()

    def test_continuation_reads_only_the_exact_owned_private_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            claims = repo / "outputs/handoff/kaggle-claims.json"
            claims.parent.mkdir(parents=True)
            claim = {
                "job": "v25d-fixture",
                "session": "V25D",
                "status": "done",
                "kernel_slug": "fixture/zaic26-v25d-fixture",
                "notebook_version": 1,
            }
            claims.write_text(json.dumps({"claims": [claim]}))
            receipt = repo / "resume-receipt.json"
            receipt.write_text('{"fixture":true}')
            source = {k: claim[k] for k in ("job", "kernel_slug", "notebook_version")}
            source.update(
                receipt_path="fit/checkpoints/c00002880/resume-receipt.json",
                receipt_sha256=sha(receipt),
            )
            plan = {
                "resume": {"parent_job": claim["job"], "receipt_sha256": sha(receipt)}
            }
            api = Mock()
            api.build_kaggle_client.return_value.__enter__ = Mock()
            api.build_kaggle_client.return_value.__exit__ = Mock()
            api.kernels_output.return_value = ([receipt], None)
            metadata = Mock(return_value={"isPrivate": True})
            pre = {"required_private_kernels": [source]}
            self.assertEqual(
                dependencies(repo, api, metadata, plan, pre, repo / "launch"),
                ([], [claim["kernel_slug"]]),
            )
            call = api.kernels_output.call_args
            self.assertEqual(call.args[0], claim["kernel_slug"] + "/1")
            self.assertIn("resume", call.kwargs["file_pattern"])
            sidecar = repo / (claim["kernel_slug"].split("/")[1] + ".log")
            sidecar.write_text("notebook log outside SDK output filter")
            api.kernels_output.return_value = ([receipt, sidecar], None)
            self.assertEqual(
                dependencies(repo, api, metadata, plan, pre, repo / "launch"),
                ([], [claim["kernel_slug"]]),
            )
            for unexpected in (repo / "foreign.log", repo / "optimizer.pt"):
                api.kernels_output.return_value = ([receipt, unexpected], None)
                with self.assertRaisesRegex(ValueError, "differs from its pin"):
                    dependencies(repo, api, metadata, plan, pre, repo / "launch")
            api.kernels_output.return_value = ([receipt, sidecar], None)
            receipt.write_text('{"changed":true}')
            with self.assertRaisesRegex(ValueError, "differs"):
                dependencies(repo, api, metadata, plan, pre, repo / "launch")
            source["job"] = "v24a-other"
            with self.assertRaisesRegex(ValueError, "lane D"):
                dependencies(repo, api, metadata, plan, pre, repo / "launch")

    def test_release_is_explicit_unique_and_not_returned(self):
        with tempfile.TemporaryDirectory() as directory:
            bus = Path(directory)
            (bus / "A2D.json").write_text('{"released_to_D":[]}')
            (bus / "D2A.json").write_text('{"released_to_A":[]}')
            for account in ("acc5", "acc7", "acc13", "acc1"):
                with self.assertRaises(ValueError):
                    released(bus, account)
            (bus / "A2D.json").write_text('{"released_to_D":[{"account":"acc5"}]}')
            released(bus, "acc5")
            (bus / "D2A.json").write_text('{"released_to_A":[{"account":"acc5"}]}')
            with self.assertRaisesRegex(ValueError, "returned"):
                released(bus, "acc5")
            (bus / "D2A.json").write_text('{"released_to_A":[]}')
            (bus / "A2D.json").write_text(
                '{"released_to_D":[{"account":"acc5"},{"account":"acc5"}]}'
            )
            with self.assertRaises(ValueError):
                released(bus, "acc5")

    def test_additional_loan_requires_release_and_respects_return_deadline(self):
        with tempfile.TemporaryDirectory() as directory:
            bus = Path(directory)
            (bus / "D2A.json").write_text('{"released_to_A":[]}')
            row = {"account": "acc21", "available_until": "2026-11-15T00:30:00+07:00"}
            (bus / "A2D.json").write_text(json.dumps({"released_to_D": [row]}))
            stamp = datetime.fromisoformat("2026-11-14T19:30:00+07:00")
            released(bus, "acc21", deadline="2026-11-14T23:45:00+07:00", at=stamp)
            with self.assertRaisesRegex(ValueError, "explicit account release"):
                released(bus, "acc22", at=stamp)
            for deadline in ("2026-11-15T00:30:01+07:00", "2026-11-16T00:00:00+07:00"):
                with self.assertRaisesRegex(ValueError, "expires"):
                    released(bus, "acc21", deadline=deadline, at=stamp)
            with self.assertRaisesRegex(ValueError, "expires"):
                released(
                    bus, "acc21", at=datetime.fromisoformat(row["available_until"])
                )
            with self.assertRaisesRegex(ValueError, "timezone"):
                released(bus, "acc21", deadline="2026-11-14T23:45:00", at=stamp)
            row["account"] = "acc13"
            (bus / "A2D.json").write_text(json.dumps({"released_to_D": [row]}))
            with self.assertRaisesRegex(ValueError, "outside lane D"):
                released(bus, "acc13", at=stamp)

    def test_seal_detects_changed_plan_worker_notebook_and_packed_input(self):
        with tempfile.TemporaryDirectory() as directory:
            launch = Path(directory) / "v25d-fixture/launch"
            plan = {
                "job": "v25d-fixture",
                "authorization": "USER-APPROVED v25-D KB",
                "training": True,
                "hard_wall_seconds": 600,
                "pins": {},
            }
            pre = seal(plan, b"print('fixture')", launch)
            pre["passed"] = True
            (launch / "cpu-preflight.json").write_text(json.dumps(pre))
            self.assertEqual(sealed(launch)[0], plan)
            for name in (
                "plan.local.json",
                "kernel/notebook.ipynb",
                "input/v22-worker.py",
                "input/v22-plan.zlib",
            ):
                path = launch / name
                before = path.read_bytes()
                path.write_bytes(before + b" ")
                if name == "input/v22-plan.zlib":
                    # zlib allows trailing bytes; replacing its payload must fail.
                    path.write_bytes(b"not a plan")
                with self.assertRaises((ValueError, zlib.error)):
                    sealed(launch)
                path.write_bytes(before)
            self.assertEqual(sealed(launch)[0], plan)

    def test_scoring_file_cannot_be_uploaded_even_with_a_new_valid_seal(self):
        with tempfile.TemporaryDirectory() as directory:
            launch = Path(directory) / "v25d-fixture/launch"
            plan = {
                "job": "v25d-fixture",
                "authorization": "USER-APPROVED v25-D KB",
                "training": True,
                "hard_wall_seconds": 600,
                "pins": {"scoring/gold.jsonl": "fixture"},
            }
            pre = seal(plan, b"print('fixture')", launch)
            (launch / "cpu-preflight.json").write_text(
                json.dumps({**pre, "passed": True})
            )
            with self.assertRaisesRegex(ValueError, "labels"):
                sealed(launch)

    def test_sharing_refuses_other_lanes_before_network_mutation(self):
        api = Mock()
        for ref in ("other/zaic26-v25d-fixture", "owner/zaic26-v24a-fixture"):
            with self.assertRaisesRegex(ValueError, "another lane"):
                share_owned(
                    api, Mock(), Mock(), "datasets", ref, "owner", Path("unused")
                )
        api.build_kaggle_client.assert_not_called()

    @unittest.skipUnless(importlib.util.find_spec("kagglesdk"), "optional Kaggle SDK")
    def test_group_addition_preserves_other_bindings_and_owner(self):
        before = {
            "owner": {"user": {"avatar": {"userName": "owner"}}},
            "bindings": [
                {"role": "CANONICAL_ROLE_VIEWER", "members": [{"user": {"id": 123}}]},
                {"role": "CANONICAL_ROLE_EDITOR"},
            ],
        }
        after = copy.deepcopy(before)
        after["bindings"][1]["members"] = [{"group": {"id": 5572999}}]
        api = Mock()
        client = api.build_kaggle_client.return_value.__enter__ = Mock()
        api.build_kaggle_client.return_value.__exit__ = Mock()
        iam = client.return_value.security.iam_client
        iam.get_iam_policy.side_effect = [
            Mock(to_dict=lambda: before),
            Mock(to_dict=lambda: after),
        ]
        metadata = Mock(return_value={"id": 42, "isPrivate": True})
        principals = lambda policy: {
            json.dumps(m, sort_keys=True)
            for b in policy["bindings"]
            for m in b.get("members", [])
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sharing.json"
            share_owned(
                api,
                metadata,
                principals,
                "datasets",
                "owner/zaic26-v25d-fixture",
                "owner",
                path,
            )
            self.assertTrue(json.loads(path.read_text())["group_editor_verified"])
            iam.set_iam_policy.assert_called_once()


if __name__ == "__main__":
    unittest.main()
