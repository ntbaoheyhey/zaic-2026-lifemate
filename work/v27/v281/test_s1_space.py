"""Safety properties of the scoped destructive operation, without Docker calls."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import s1_space as module

class Safety(unittest.TestCase):
    def test_missing_approval_never_calls_docker(self):
        with tempfile.TemporaryDirectory() as d, patch.object(module,'OUT',Path(d)), patch.object(module,'command') as call:
            (Path(d)/'plan.json').write_text('{}')
            with self.assertRaises(FileNotFoundError):
                module.main('execute')
            call.assert_not_called()

    def test_tampered_approval_never_calls_docker(self):
        with tempfile.TemporaryDirectory() as d, patch.object(module,'OUT',Path(d)), patch.object(module,'command') as call:
            (Path(d)/'plan.json').write_text('{}')
            (Path(d)/'approval.json').write_text('{"plan_sha256":"wrong","explicit_user_answer":"yes"}')
            with self.assertRaises(AssertionError):
                module.main('execute')
            call.assert_not_called()

    def test_retained_objects_and_archives_must_survive(self):
        retained = {'images':{'retained':{'pin':'same'}},'containers':{},'archives':{'a':[1,2,3]},
                    'caches':{'retained':{'Parents':[],'Description':'runtime','Type':'regular'}}}
        before = copy.deepcopy(retained)
        before['images'].update({pin:{} for pin in module.IMAGES.values()})
        before['containers'].update({cid:{} for cid in module.CONTAINERS})
        before['caches'].update({cid:{} for cid in module.CACHES})
        module.verify_preserved(before, retained)
        for field in ('images','archives','caches'):
            with self.subTest(field=field):
                broken = copy.deepcopy(retained)
                broken[field] = {}
                with self.assertRaises(AssertionError):
                    module.verify_preserved(before, broken)

if __name__ == '__main__':
    unittest.main()
