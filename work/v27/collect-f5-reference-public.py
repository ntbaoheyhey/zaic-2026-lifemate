"""Collect the terminal matched F5 public reference with the proven D collector."""
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / p) for p in ('scripts', 'src', '.worktrees/v26d/scripts',
    'outputs/handoff/v22/A/g1/operations-source-v1',
    'outputs/kaggle/group-sharing-20261105-01')]
from v25_collect import authenticate
from v26_kaggle import collect

job = 'v26d-f5-public-recovery-date-v27-01'
claim = next(c for c in json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
             if c['job'] == job)
assert claim['account'] == 'acc6' and claim['session'] == 'V27'
print(json.dumps(collect(root, job, authenticate(root, 'acc6'))))
