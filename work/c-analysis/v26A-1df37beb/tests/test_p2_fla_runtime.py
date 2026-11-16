import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from p2_fla_runtime import require_fla


class FlaRuntimeTests(unittest.TestCase):
    def test_requires_real_pinned_fla_functions(self):
        function = SimpleNamespace(__module__="fla.ops.gated_delta_rule")
        module = SimpleNamespace(
            chunk_gated_delta_rule=function, fused_recurrent_gated_delta_rule=function
        )
        with (
            patch("p2_fla_runtime.importlib.metadata.version", return_value="0.6.0"),
            patch("p2_fla_runtime.importlib.import_module", return_value=module),
        ):
            self.assertEqual(len(require_fla()["implementations"]), 2)
            module.chunk_gated_delta_rule = None
            with self.assertRaisesRegex(ValueError, "not using"):
                require_fla()
        with (
            patch("p2_fla_runtime.importlib.metadata.version", return_value="0.7.0"),
            self.assertRaisesRegex(ValueError, "differ"),
        ):
            require_fla()
