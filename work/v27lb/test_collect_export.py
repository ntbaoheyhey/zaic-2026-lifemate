"""Refuse broad or oversized downloads in the metadata-only export collector."""
import unittest

from collect_export import metadata_selection


class MetadataSelectionTest(unittest.TestCase):
    def test_weights_archives_and_path_traversal_never_selected(self):
        listing = {'merge-result.json': 100, 'release/release.json': 200,
                   'release/package/models/llm/model.safetensors': 9_000_000_000,
                   '../merge-result.json': 5, '/merge-result.json': 5,
                   'outputs.zip': 10_000_000_000, 'fit/adapter.json': 10}
        self.assertEqual(metadata_selection(listing), {'merge-result.json': 100, 'release/release.json': 200})

    def test_oversized_or_invalid_metadata_refused(self):
        for size in (True, -1, 8 * 2**20 + 1, '100'):
            with self.subTest(size=size), self.assertRaises(ValueError):
                metadata_selection({'merge-result.json': size})

    def test_total_budget_refused(self):
        names = ['runtime.json', 'wall-result.json', 'merge-result.json', 'release/release.json', 'install.log']
        with self.assertRaises(ValueError):
            metadata_selection(dict.fromkeys(names, 8 * 2**20))


if __name__ == '__main__':
    unittest.main()
