"""Seal the checked S3 context only after both complete raw parity reviews."""
import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / '.worktrees/ship/scripts'), str(root / '.worktrees/ship/src')]
from lifemate.run_io import atomic_json
from v24_release_seal import qualification, seal

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--execute', action='store_true')
args = parser.parse_args()
bus = root / 'outputs/handoff/v22'
out = root / 'outputs/release/v27-s3'
context = out / 'context-v278'
source = out / 'qualification-preparation-v278/source'
checker = bus / 'C/v27C-S3-full-parity-v278.json'
producer = out / 'parity-evidence-v278/summary.json'
required = [checker, producer]
missing = [str(p.relative_to(root)) for p in required if not p.exists()]
if missing:
    print(json.dumps({'status': 'BLOCKED_RAW_PARITY', 'missing': missing, 'mutated': False}))
    raise SystemExit(2 if args.execute else 0)
assert datetime.now().astimezone().isoformat() < '2026-11-16T20:30:00+07:00'
release = load(context / 'release.json')
assert release['status'] == 'qualification'
assert release['source_commit'] == 'f616445c4b17ac671406813d2f2d62c985e3b3f4'
reviews = [load(p) for p in required]
assert reviews[0]['separate_checker'] and not reviews[0]['producer_metrics_read']
parities = []
for review in reviews:
    assert review['verdict'] == 'GO' and review['timing_ship_gate_pass']
    assert review['qualified_release_sha256'] == sha(source / 'release.json')
    assert review['source_commit'] == release['source_commit']
    parity = root / review['parity_report']
    assert sha(parity) == review['parity_sha256']
    qualification(release, (source / 'release.json').read_bytes(), load(parity))
    parities.append(parity)
for key in ('p50_identical', 'p30_unexpected', 'notebook_identical', 'timeouts_at_50s', 'T4_over_27_5s'):
    assert reviews[0][key] == reviews[1][key]
for name in ('v27C-VK2-source.json', 'v27C-G1d-dossier.json', 'v27C-controller-freeze.json', 'v27C-S3-preseal-output-contract.json'):
    assert load(bus / 'C' / name)['verdict'] == 'GO'
assert load(context / 'config/controller.json')['max_recovery_calls'] == 3
target = out / 'seal-v278'
assert not target.exists(), 'Preserve an existing seal attempt and diagnose before retry'
if not args.execute:
    print(json.dumps({'status': 'READY_TO_SEAL', 'source_commit': release['source_commit'], 'mutated': False}))
    raise SystemExit
target.mkdir()
(target / 'materialized-release-before-seal.json').write_bytes((context / 'release.json').read_bytes())
result = seal(context, source / 'release.json', parities[0])
result.update(time=datetime.now().astimezone().isoformat(),
              source_commit=release['source_commit'],
              parity_checker_sha256=sha(checker),
              original_context_sha256=sha(target / 'materialized-release-before-seal.json'),
              image_approved=False, VK2_done=False)
atomic_json(target / 'receipt.json', result)
print(json.dumps(result))
