import copy
import unittest
from parity_private_grants import scoped_bindings, private_v1, principals


class Grants(unittest.TestCase):
    def setUp(self):
        self.before = {'owner': {'user': {'id': 1}}, 'bindings': [
            {'role': 'CANONICAL_ROLE_EDITOR', 'members': [{'group': {'id': 5572999}}, {'user': {'id': 2}}]},
            {'role': 'CANONICAL_ROLE_VIEWER', 'members': [{'user': {'id': 3}}]}]}

    def test_exact_one_viewer_keeps_every_principal(self):
        old = copy.deepcopy(self.before)
        result = scoped_bindings(self.before, 9)
        self.assertEqual(self.before, old)
        self.assertEqual(principals({'bindings': result}) - principals(old), {('CANONICAL_ROLE_VIEWER', 'user', '9')})
        self.assertTrue(principals(old) <= principals({'bindings': result}))

    def test_missing_viewer_role(self):
        self.before['bindings'].pop()
        result = scoped_bindings(self.before, 9)
        self.assertEqual(result[0], self.before['bindings'][0])
        self.assertEqual(len(result), 2)

    def test_explicit_reader_with_403_refuses(self):
        for user in (2, 3):
            with self.assertRaises(AssertionError):
                scoped_bindings(self.before, user)

    def test_owner_or_organizer_missing_refuses(self):
        for key in ('owner', 'bindings'):
            broken = copy.deepcopy(self.before)
            del broken[key]
            with self.assertRaises(AssertionError):
                scoped_bindings(broken, 9)

    def test_private_version_changes_refuse(self):
        good = {'isPrivate': True, 'currentVersionNumber': 1, 'versions': [{'versionNumber': 1}]}
        private_v1(good)
        for bad in ({**good, 'isPrivate': False}, {**good, 'currentVersionNumber': 2},
                    {**good, 'versions': [{'versionNumber': 1}, {'versionNumber': 2}]}):
            with self.assertRaises(AssertionError):
                private_v1(bad)


if __name__ == '__main__':
    unittest.main()
