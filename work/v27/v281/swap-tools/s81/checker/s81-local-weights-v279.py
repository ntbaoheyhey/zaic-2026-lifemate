"""Separately rehash actual s81 local tensors and exact merge provenance."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[6]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s81', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(root / 'work/v27'))
from s81_export_contract_v279 import ASR, BUS, JOB, LOCAL, evidence, load, sha
from v24_release_collect import COUNTS, verify_model

target = BUS / 'C/v27C-s81-local-weights-v279.json'
assert not target.exists()
qualified, terminal, pins = evidence()
assert load(LOCAL / 'release/release.json') == qualified
assert sha(LOCAL / 'release/release.json') == pins['release_sha256']
for model, record in qualified['models'].items():
    verify_model(LOCAL / 'release/package/models' / model, record)
for name, pin in qualified['models']['asr']['files_sha256'].items():
    original = ASR / name
    cloned = LOCAL / 'release/package/models/asr' / name
    assert sha(original) == sha(cloned) == pin
    assert original.stat().st_ino != cloned.stat().st_ino and cloned.stat().st_nlink == 1
collection = load(LOCAL / 'collection.json')
assert collection['pins'] == pins and collection['job'] == JOB
assert not collection['B_files_written'] and not collection['claim_mutations']
assert not list(LOCAL.rglob('*.part'))
receipt = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
    'separate_checker': True, 'job': JOB, **pins, 'models': qualified['models'],
    'parameters_conservative': COUNTS, 'collection_sha256': sha(LOCAL / 'collection.json'),
    'free_gib': shutil.disk_usage(root).free / 2**30,
    'scope': 'Exact local inference tensors and ASR clone only; no parity, image or final-selection approval.',
    'image_approved': False, 'final_llm_selected': False}
target.write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({k: receipt[k] for k in ('verdict', 'job', 'parameters_conservative', 'free_gib', 'scope')}))
