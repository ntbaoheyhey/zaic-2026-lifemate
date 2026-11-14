"""Incomplete exports must not silently become empty-vocabulary tokenizers."""

import json
import tempfile
import unittest
from pathlib import Path

from tokenizer_files import validate_local_tokenizer


class TokenizerExportTests(unittest.TestCase):
    def test_metadata_only_export_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tokenizer_config.json").write_text("{}")
            (root / "chat_template.jinja").write_text("{{ messages }}")
            with self.assertRaisesRegex(ValueError, "missing tokenizer.json"):
                validate_local_tokenizer(root)

    def test_truncated_and_empty_vocabulary_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tokenizer_config.json").write_text("{}")
            for value in ('{"model":', '{"model":{"vocab":{}}}', "[]"):
                with self.subTest(value=value):
                    (root / "tokenizer.json").write_text(value)
                    with self.assertRaises((ValueError, TypeError)):
                        validate_local_tokenizer(root)

    def test_complete_export_accepts_external_or_embedded_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tokenizer.json").write_text(
                json.dumps({"model": {"type": "BPE", "vocab": {"a": 0}}})
            )
            (root / "tokenizer_config.json").write_text(
                json.dumps({"chat_template": "{{ messages }}"})
            )
            validate_local_tokenizer(root)
            (root / "tokenizer_config.json").write_text("{}")
            (root / "chat_template.jinja").write_text("{{ messages }}")
            validate_local_tokenizer(root)
