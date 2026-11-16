"""Reject wrong slugs and require the scoped driver to restore prior jobs."""
import unittest

import launch_retained_pair as launch


class RetainedLauncherTests(unittest.TestCase):
    def test_short_known_private_input_slug(self):
        for job in launch.JOBS.values():
            slug = launch.input_slug(job)
            self.assertLessEqual(len(slug), 50)
            self.assertTrue(slug.startswith('zaic26-v27lb-'))
        with self.assertRaises(ValueError):
            launch.input_slug('v27lb-unknown-public-01')

    def test_scoped_configuration_restores_driver(self):
        previous = launch.driver.JOBS
        with launch.configured():
            self.assertEqual(launch.driver.JOBS, launch.JOBS)
            self.assertEqual(launch.driver.ACCOUNTS, {'public': 'acc16', 'a152': 'acc17'})
            self.assertIs(launch.driver.local_contract, launch.local_contract)
        self.assertIs(launch.driver.JOBS, previous)


if __name__ == '__main__':
    unittest.main()
