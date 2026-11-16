"""Exercise fail-closed V27LB ownership and byte-preservation seal checks."""
import copy
import hashlib
import json
import tempfile
import unittest
import zlib
from pathlib import Path

from transport import sealed_b


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.launch = Path(self.tmp.name) / 'v27lb-fixture-public-01/launch'
        (self.launch / 'input').mkdir(parents=True)
        (self.launch / 'kernel').mkdir()
        self.plan = {'job': self.launch.parent.name, 'session': 'V27LB',
                     'v27lb_authorization': 'USER-APPROVED v27.9-B4', 'training': False,
                     'hard_wall_seconds': 11520, 'pins': {'scripts/fixture.py': 'fixture'}}

    def seal(self, plan=None, panel='public'):
        plan = plan or self.plan
        prefix = 'public' if panel == 'public' else 'v22'
        raw = json.dumps(plan).encode()
        worker, notebook = b'pass\n', b'{"cells": []}'
        (self.launch / 'plan.local.json').write_bytes(raw)
        (self.launch / f'input/{prefix}-plan.zlib').write_bytes(zlib.compress(raw))
        (self.launch / f'input/{prefix}-worker.py').write_bytes(worker)
        (self.launch / 'kernel/notebook.ipynb').write_bytes(notebook)
        digest = lambda b: hashlib.sha256(b).hexdigest()
        pre = {'panel': panel, 'passed': True, 'plan_sha256': digest(raw),
               'notebook_sha256': digest(notebook), 'worker_sha256': digest(worker)}
        (self.launch / 'cpu-preflight.json').write_text(json.dumps(pre))

    def test_public_and_a152_valid_seals(self):
        for panel in ('public', 'A152'):
            self.seal(panel=panel)
            self.assertEqual(sealed_b(self.launch)[0], self.plan)

    def test_wrong_ownership_authority_and_training_rejected(self):
        for patch in ({'job': 'v26a-fixture-public-01'}, {'session': 'V27'},
                      {'v27lb_authorization': 'other'}, {'training': True},
                      {'hard_wall_seconds': 11521}, {'pins': {'pools/new.jsonl': 'a'}},
                      {'pins': {'g1-evaluation/scoring.json': 'a'}}):
            self.seal({**copy.deepcopy(self.plan), **patch})
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                sealed_b(self.launch)

    def test_notebook_worker_and_plan_tampering_rejected(self):
        for path in ('kernel/notebook.ipynb', 'input/public-worker.py', 'plan.local.json'):
            self.seal()
            with (self.launch / path).open('ab') as stream:
                stream.write(b' ')
            with self.subTest(path=path), self.assertRaises(ValueError):
                sealed_b(self.launch)
        self.seal()
        (self.launch / 'input/public-plan.zlib').write_bytes(zlib.compress(b'{}'))
        with self.assertRaises(ValueError):
            sealed_b(self.launch)


if __name__ == '__main__':
    unittest.main()
