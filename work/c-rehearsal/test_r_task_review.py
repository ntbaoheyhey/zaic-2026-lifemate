"""Reject changed ancestry and bundle contents in the independent R review."""

import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from r_task_review import inventory, requested_synthetic_view, train_visible


class TrainVisibleTests(unittest.TestCase):
    def setUp(self):
        self.original = {
            "id": "train_fixture",
            "audio_text": "clean current",
            "context": {"installed_apps": {}},
            "history": [
                {"role": "user", "audio": "clip.wav", "audio_text": "clean past"},
                {"role": "assistant", "text": "unchanged"},
            ],
            "label": {"tool_calls": []},
        }
        self.noisy = {
            "parent_id": "train_fixture",
            "function_masked": False,
            "messages": [
                {"role": "user", "content": "noisy past"},
                {"role": "user", "content": "PREFIX:noisy current"},
            ],
        }

    def test_noisy_updates_all_user_turns_without_labels_or_mutation(self):
        before = copy.deepcopy(self.original)
        value = train_visible(self.original, self.noisy, "chosen", "noisy", "PREFIX:")
        self.assertEqual(value["audio_text"], "noisy current")
        self.assertEqual(
            value["history"][0], {"role": "user", "audio_text": "noisy past"}
        )
        self.assertEqual(value["history"][1], before["history"][1])
        self.assertNotIn("label", value)
        self.assertEqual(self.original, before)

    def test_gold_keeps_original_visible_history(self):
        value = train_visible(self.original, {}, "chosen", "gold", "PREFIX:")
        self.assertEqual(value["history"], self.original["history"])
        self.assertEqual(value["audio_text"], "clean current")

    def test_rejects_wrong_source_or_masked_noise(self):
        for update in ({"parent_id": "another"}, {"function_masked": True}):
            with self.subTest(update=update), self.assertRaises(ValueError):
                train_visible(
                    self.original, self.noisy | update, "chosen", "noisy", "PREFIX:"
                )

    def test_rejects_missing_or_empty_speech(self):
        for messages in (
            self.noisy["messages"][:1],
            [
                {"role": "user", "content": "past"},
                {"role": "user", "content": "PREFIX:"},
            ],
        ):
            with self.subTest(messages=messages), self.assertRaises(ValueError):
                train_visible(
                    self.original,
                    self.noisy | {"messages": messages},
                    "chosen",
                    "noisy",
                    "PREFIX:",
                )

    def test_rejects_unrecognised_view(self):
        with self.assertRaises(ValueError):
            train_visible(self.original, self.noisy, "chosen", "altered", "PREFIX:")

    def test_synthetic_noisy_view_cannot_silently_reuse_clean_fixture(self):
        original = {k: v for k, v in self.original.items() if k != "label"}
        expected = requested_synthetic_view(original, self.noisy["messages"], "PREFIX:")
        self.assertNotEqual(original, expected)
        self.assertEqual(expected["audio_text"], "noisy current")
        self.assertEqual(expected["history"][0]["audio_text"], "noisy past")
        self.assertEqual(original["audio_text"], "clean current")


class InventoryTests(unittest.TestCase):
    def test_rejects_changed_and_unpinned_files(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory)
            content = b"invented\n"
            (bundle / "gold.jsonl").write_bytes(content)
            manifest = {
                "files_sha256": {"gold.jsonl": hashlib.sha256(content).hexdigest()}
            }
            (bundle / "manifest.json").write_text(json.dumps(manifest))
            inventory(bundle, manifest)
            (bundle / "gold.jsonl").write_bytes(b"changed\n")
            with self.assertRaises(ValueError):
                inventory(bundle, manifest)
            (bundle / "gold.jsonl").write_bytes(content)
            (bundle / "scoring.local.jsonl").write_text("hidden")
            with self.assertRaises(ValueError):
                inventory(bundle, manifest)

    def test_rejects_escaped_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            bundle = base / "bundle"
            bundle.mkdir()
            (base / "external").write_bytes(b"same")
            (bundle / "gold.jsonl").symlink_to(base / "external")
            manifest = {
                "files_sha256": {"gold.jsonl": hashlib.sha256(b"same").hexdigest()}
            }
            (bundle / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):
                inventory(bundle, manifest)


if __name__ == "__main__":
    unittest.main()
