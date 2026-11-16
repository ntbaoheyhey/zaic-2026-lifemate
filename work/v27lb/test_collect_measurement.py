"""Exercise evidence-only and cached identity refusal boundaries."""
import json
import tempfile
import unittest
from pathlib import Path

from collect_measurement import checked_terminal, selection


class MeasurementCollectionTest(unittest.TestCase):
    def test_weights_archives_training_and_traversal_are_excluded(self):
        files = {'p0/public.jsonl': 100, 'p1/A152.traces.jsonl': 200,
                 'fit/adapter_model.safetensors': 8_000_000_000,
                 'result.zip': 99, '../wall-result.json': 10,
                 '/wall-result.json': 10, 'fit/training.json': 100}
        self.assertEqual(selection(files), {'p0/public.jsonl': 100, 'p1/A152.traces.jsonl': 200})

    def test_size_and_total_budget_are_enforced(self):
        for size in (True, -1, '10', 64 * 2**20 + 1):
            with self.subTest(size=size), self.assertRaises(ValueError):
                selection({'wall-result.json': size})
        with self.assertRaises(ValueError):
            selection(dict.fromkeys(['wall-result.json', 'install.log', 'input-provenance.json',
                                     'p0/public.traces.jsonl', 'p1/public.traces.jsonl'], 64 * 2**20))

    def test_changed_version_or_nonterminal_cached_receipt_is_refused(self):
        claim = {'job': 'fixture', 'kernel_slug': 'owned/fixture', 'notebook_version': 1}
        row = {**claim, 'remote_status': 'COMPLETE', 'weights_downloaded': False, 'files_sha256': {}}
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            for patch in ({'notebook_version': 2}, {'kernel_slug': 'other/fixture'},
                          {'remote_status': 'RUNNING'}, {'job': 'other'}, {'weights_downloaded': True}):
                (out / 'collection.json').write_text(json.dumps({**row, **patch}))
                with self.subTest(patch=patch), self.assertRaises(AssertionError):
                    checked_terminal(out, claim)


if __name__ == '__main__':
    unittest.main()
