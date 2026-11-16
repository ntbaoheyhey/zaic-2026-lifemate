import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "make_dev_ab", Path(__file__).resolve().parents[1] / "scripts/make_dev_ab.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class DevSplitTests(unittest.TestCase):
    def fixtures(self):
        ids = [f"example_{i}" for i in range(232)]
        rows = [
            {
                "id": ident,
                "label": {
                    "tool_calls": []
                    if i % 7 == 0
                    else [
                        {
                            "name": "sys.ask_missing_info"
                            if i % 3 == 0
                            else "synthetic.write"
                        }
                    ]
                },
            }
            for i, ident in enumerate(ids)
        ]
        return {"dataset_sha256": "synthetic", "partitions": {"dev": ids}}, rows

    def test_disjoint_complete_protected_and_deterministic(self):
        manifest, rows = self.fixtures()
        a = module.build_dev_ab(manifest, rows)
        b = module.build_dev_ab(manifest, list(reversed(rows)))
        self.assertEqual(a, b)
        x, y = set(a["partitions"]["dev-A"]), set(a["partitions"]["dev-B"])
        self.assertFalse(x & y)
        self.assertEqual(x | y, set(manifest["partitions"]["dev"]))
        self.assertTrue(set(manifest["partitions"]["dev"][:75]) <= x)
        self.assertEqual((len(x), len(y)), (152, 80))
        self.assertEqual(sum(a["dev_b_strata"].values()), 80)

    def test_invalid_or_duplicate_input_is_rejected(self):
        manifest, rows = self.fixtures()
        with self.assertRaises(ValueError):
            module.build_dev_ab(manifest, rows, b_count=200)
        with self.assertRaises(ValueError):
            module.build_dev_ab(manifest, [*rows, rows[0]])
