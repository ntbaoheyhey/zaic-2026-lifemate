import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'scripts'))
from export_remote import bake_with_second
from v23_soup import second_spec


class ExportCompositionTests(unittest.TestCase):
    def settings(self):
        first = {'job': 'one', 'base_sha256': {'base': 'pin'}, 'controller': {},
                 'alpha': 1.0, 'inference_transform': 'untied-merge-cache-i10'}
        second = dict(first, job='two')
        return {'fit_spec': dict(first, soup={'method': 'uniform-merged-weights',
                'coefficients': [0.5, 0.5], 'second': second}), 'training': 'first'}

    def invoke(self, settings, locate, bake):
        return bake_with_second(settings, bake=bake, locate=locate,
                                second_spec=second_spec, inputs='inputs', destination='staged')

    def test_plain_export_is_unchanged(self):
        settings = self.settings()
        del settings['fit_spec']['soup']
        locate, bake = Mock(), Mock(return_value='ok')
        self.assertEqual(self.invoke(settings, locate, bake), 'ok')
        locate.assert_not_called()
        self.assertIs(bake.call_args.args[0], settings)

    def test_soup_binds_exact_second_spec_and_preserves_input(self):
        settings = self.settings()
        prior = copy.deepcopy(settings)
        locate, bake = Mock(return_value=Path('second')), Mock(return_value='ok')
        self.assertEqual(self.invoke(settings, locate, bake), 'ok')
        locate.assert_called_once_with('inputs', settings['fit_spec']['soup']['second'], flat_destination='staged')
        self.assertEqual(bake.call_args.args[0]['soup_training'], 'second')
        self.assertEqual(bake.call_args.args[0]['fit_spec'], settings['fit_spec'])
        self.assertEqual(settings, prior)

    def test_missing_second_checkpoint_blocks_bake(self):
        bake = Mock()
        with self.assertRaises(ValueError):
            self.invoke(self.settings(), Mock(side_effect=ValueError('missing pinned source')), bake)
        bake.assert_not_called()

    def test_changed_base_or_coefficient_blocks_locate(self):
        for mutation in ('base', 'coefficient'):
            settings = self.settings()
            if mutation == 'base':
                settings['fit_spec']['soup']['second']['base_sha256'] = {'base': 'changed'}
            else:
                settings['fit_spec']['soup']['coefficients'] = [0.7, 0.3]
            locate, bake = Mock(), Mock()
            with self.assertRaises(ValueError):
                self.invoke(settings, locate, bake)
            locate.assert_not_called()
            bake.assert_not_called()


if __name__ == '__main__':
    unittest.main()
