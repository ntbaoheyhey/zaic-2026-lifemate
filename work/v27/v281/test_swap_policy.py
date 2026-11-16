import ast
import unittest
from common import ROOT
from swap_policy import eligible
from derive_swap_tools import FILES, transform


class Swap(unittest.TestCase):
    def test_score_boundary_and_time(self):
        self.assertTrue(eligible(58.83, '2026-11-16T17:30:00+07:00', 1, 70, True))
        self.assertFalse(eligible(58.82, '2026-11-16T17:00:00+07:00', 1, 70, True))
        self.assertFalse(eligible(58.83, '2026-11-16T17:30:01+07:00', 1, 70, True))

    def test_no_inherited_timing_or_binding_exception(self):
        for timeouts, slow, binding in ((4, 66, True), (1, 71, True), (0, 50, False), (-1, 0, True)):
            self.assertFalse(eligible(60, '2026-11-16T17:00:00+07:00', timeouts, slow, binding))

    def test_all_host_templates_keep_paths_isolated(self):
        for key in ('s81', 's82', 's83'):
            for name in FILES:
                code = transform(key, name, (ROOT / 'work/v27' / name).read_text())
                ast.parse(code)
                self.assertNotIn('v27C-c720-', code)
                self.assertNotIn('outputs/release/v27-g1d-c720', code)
                self.assertNotIn('timing_authority(', code)
                self.assertNotIn("['lanes']['A']", code)
                if name == 'build-c720-v279.py':
                    self.assertLess(code.index('require_final_choice('), code.index("['docker', 'build'"))


if __name__ == '__main__':
    unittest.main()
