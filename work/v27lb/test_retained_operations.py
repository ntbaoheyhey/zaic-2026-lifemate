"""Preserve known collection boundaries under the c720-scoped adapter."""
import unittest

import retained_operations as operations


class RetainedOperationTests(unittest.TestCase):
    def test_scope_restored_and_unknown_job_refused(self):
        before = operations.collector.JOBS, operations.scorer.JOBS
        with operations.configured():
            self.assertEqual(operations.collector.JOBS, operations.JOBS)
            self.assertEqual(operations.scorer.JOBS, operations.JOBS)
            with self.assertRaises(ValueError):
                operations.collector.identity('v27lb-unregistered-public-01')
        self.assertEqual(before, (operations.collector.JOBS, operations.scorer.JOBS))

    def test_oversized_evidence_refused_and_models_excluded(self):
        with operations.configured():
            with self.assertRaises(ValueError):
                operations.collector.selection({'p0/public.jsonl': 65 * 2**20})
            self.assertEqual(operations.collector.selection({'model.safetensors': 10**10}), {})
            self.assertEqual(operations.collector.selection({'../p0/public.jsonl': 10}), {})


if __name__ == '__main__':
    unittest.main()
