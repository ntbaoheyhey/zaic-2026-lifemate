"""Test exact G1g namespaces and restore shared in-process adapters."""
import unittest
from contextlib import nullcontext

import g1g_final_operations as operations
import launch_g1g_final as launcher


class FinalAdapterTests(unittest.TestCase):
    def test_known_short_slugs_only(self):
        for job in launcher.JOBS.values():
            self.assertLessEqual(len(launcher.input_slug(job)), 50)
        with self.assertRaises(ValueError):
            launcher.input_slug('v27lb-g1d-c720-a152-01')

    def test_launcher_scope_restored(self):
        previous = launcher.driver.JOBS, launcher.driver.soup_installed
        with launcher.configured():
            self.assertEqual(launcher.driver.ACCOUNTS, {'public': 'acc20', 'a152': 'acc18'})
            self.assertEqual(launcher.driver.JOBS, launcher.JOBS)
            self.assertIs(launcher.driver.soup_installed, nullcontext)
        self.assertEqual(previous, (launcher.driver.JOBS, launcher.driver.soup_installed))

    def test_collection_refusal_and_scope_restoration(self):
        previous = operations.collector.JOBS, operations.scorer.JOBS
        with operations.configured():
            self.assertEqual(operations.collector.JOBS, launcher.JOBS)
            self.assertIs(operations.collector.soup_installed, nullcontext)
            with self.assertRaises(ValueError):
                operations.collector.identity('v27lb-unregistered-public-01')
            with self.assertRaises(ValueError):
                operations.collector.selection({'p0/public.jsonl': 65 * 2**20})
            self.assertEqual(operations.collector.selection({'model.safetensors': 10**10}), {})
        self.assertEqual(previous, (operations.collector.JOBS, operations.scorer.JOBS))


if __name__ == '__main__':
    unittest.main()
