import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import convert_asr_mlx


class ConversionTests(unittest.TestCase):
    def test_only_original_pin_and_unquantized_tied_checkpoint_can_convert(self):
        allowed = {
            "base_model": "example/base",
            "base_revision": "pin",
            "base_parameter_count": 12,
        }
        manifest = {
            "repo_id": "example/base",
            "revision": "pin",
            "base_parameter_count": 12,
        }
        config = {"thinker_config": {"text_config": {"tie_word_embeddings": True}}}
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)
            (source / "download-manifest.json").write_text(json.dumps(manifest))
            (source / "config.json").write_text(json.dumps(config))
            with patch.object(
                convert_asr_mlx,
                "read_headers",
                return_value=({"w": {"shape": [3, 4]}}, []),
            ):
                self.assertEqual(convert_asr_mlx.verify_source(source, allowed)[1], 12)
                with self.assertRaises(ValueError):
                    convert_asr_mlx.verify_source(
                        source, {**allowed, "base_revision": "changed"}
                    )
                with self.assertRaises(ValueError):
                    convert_asr_mlx.verify_source(
                        source, {**allowed, "base_parameter_count": 13}
                    )
                (source / "config.json").write_text(
                    json.dumps({**config, "quantization": {"bits": 8}})
                )
                with self.assertRaises(ValueError):
                    convert_asr_mlx.verify_source(source, allowed)
