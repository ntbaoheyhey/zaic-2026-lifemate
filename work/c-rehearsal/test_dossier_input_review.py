"""Reject provenance substitution, hidden payload changes and invalid ancestry."""

import base64
import copy
import hashlib
import unittest

from dossier_input_review import expanded_input, verify_rows, versioned_resources


class InputReviewTests(unittest.TestCase):
    def resource_pair(self):
        local = {
            "job": "stage",
            "resources": [
                {
                    "url": "https://example.test/data",
                    "files_sha256": {"x": "pin"},
                    "selected_files": ["x"],
                }
            ],
        }
        remote = copy.deepcopy(local)
        remote["resources"][0].update(
            url="https://example.test/data/versions/1",
            revision="1",
            is_private=True,
            remote_current_version=1,
            remote_versions=[{"version": 1, "status": "Ready"}],
            metadata_read_at="recorded",
        )
        return local, remote

    def test_version_binding_preserves_membership_and_rejects_changed_selection(self):
        local, remote = self.resource_pair()
        bound = versioned_resources(local, remote)
        self.assertEqual(bound[0]["revision"], "1")
        self.assertNotIn("revision", local["resources"][0])
        remote["resources"][0]["selected_files"] = []
        with self.assertRaisesRegex(ValueError, "Selected files differ"):
            versioned_resources(local, remote)

    def test_mutable_remote_history_and_foreign_resource_are_rejected(self):
        local, remote = self.resource_pair()
        remote["resources"][0]["remote_versions"].append(
            {"version": 2, "status": "Ready"}
        )
        with self.assertRaises(ValueError):
            versioned_resources(local, remote)
        local, remote = self.resource_pair()
        remote["resources"][0]["url"] = "https://example.test/foreign/versions/1"
        with self.assertRaises(ValueError):
            versioned_resources(local, remote)

    def test_launch_and_execution_both_bind_decoded_bytes(self):
        raw = b'{"fixture": 1}'
        pins = {"bundle/config.json": hashlib.sha256(raw).hexdigest()}
        plan = {
            "job": "stage",
            "files": {"bundle/config.json": base64.b64encode(raw).decode()},
            "pins": pins,
        }
        runtime = {"job": "stage", "file_pins": pins.copy()}
        self.assertEqual(expanded_input(plan, runtime)["bundle/config.json"], raw)
        runtime["file_pins"]["bundle/config.json"] = "foreign"
        with self.assertRaisesRegex(ValueError, "Execution membership"):
            expanded_input(plan, runtime)
        runtime["file_pins"] = pins.copy()
        plan["files"]["bundle/config.json"] = base64.b64encode(b"{}").decode()
        with self.assertRaisesRegex(ValueError, "Input pin"):
            expanded_input(plan, runtime)

    def test_original_row_comparison_includes_messages_and_parent(self):
        row = {
            "id": "invented-task",
            "parent_id": "train-parent",
            "messages": ["fixture"],
        }
        config = {"source_ids": [row["id"]], "excluded_ancestry": []}
        expected = {row["id"]: copy.deepcopy(row)}
        self.assertEqual(verify_rows([row], expected, config, {"train-parent"}), 1)
        row["messages"] = ["changed"]
        with self.assertRaisesRegex(ValueError, "Original row"):
            verify_rows([row], expected, config, {"train-parent"})
        row["messages"] = ["fixture"]
        config["excluded_ancestry"] = ["train-parent"]
        with self.assertRaisesRegex(ValueError, "Heldout ancestry"):
            verify_rows([row], expected, config, {"train-parent"})


if __name__ == "__main__":
    unittest.main()
