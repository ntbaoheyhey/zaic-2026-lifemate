"""Exercise the actual frozen verifier before raw parity, without loading models."""
import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--checker', action='store_true')
args = parser.parse_args()
context = root / 'outputs/release/v27-s3/context-v278'
sys.dont_write_bytecode = True
sys.path[:0] = [str(context / 'package/scripts'), str(context / 'package/src')]
from v22_release_entrypoint import verify_release

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
review_path = root / 'outputs/handoff/v22/C/v27C-S3-context-v278.json'
review = load(review_path)
assert review['verdict'] == 'GO' and review['release_sha256'] == sha(context / 'release.json')
release = verify_release(context, qualification_only=True)
assert release['status'] == 'qualification'
record = {'time': datetime.now().astimezone().isoformat(),
    'status': 'FROZEN_QUALIFICATION_VERIFIER_PASS',
    'verdict': 'GO' if args.checker else 'PRODUCED',
    'scope': 'Frozen-source qualification verification only; no GPU parity, production seal or image approval.',
    'separate_checker': args.checker, 'producer_metrics_read': False,
    'release_sha256': sha(context / 'release.json'),
    'entrypoint_sha256': sha(context / 'package/scripts/v22_release_entrypoint.py'),
    'source_commit': release['source_commit'], 'model_loaded': False,
    'source_pins_and_models_verified': True, 'eligibility_and_parameters_verified': True,
    'sealed': False, 'GPU_parity': False, 'uploadable': False}
path = root / ('outputs/handoff/v22/C/v27C-S3-frozen-verifier-v278.json' if args.checker else 'outputs/release/v27-s3/frozen-verifier-v278.json')
assert not path.exists()
path.write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps(record))
