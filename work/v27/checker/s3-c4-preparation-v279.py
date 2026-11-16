"""Check content classification boundaries and missing-evidence C4 refusal."""
import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
here = Path(__file__).parent
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
spec = importlib.util.spec_from_file_location('s3_content', here / 's3-content-v279.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
known = {'layer': 'retained-layer', 'path': 'usr/share/doc/vendor/license', 'scope': 'system_or_vendor',
         'sha256': 'a' * 64, 'size': 123, 'flags': [], 'text_match_counts': {'email': 1}}
config = {'author': 'vendor@example.org'}
previous = {'candidates': [known], 'image_config': config}
manifest = {'models': {'llm': {'files_sha256': {'model.safetensors': 'b' * 64}, 'files_bytes': {'model.safetensors': 16}}}}
passed = []


def case(name, candidate, expected, prior=None, config_override=None):
    raw = {'candidates': [candidate], 'image_config': config_override or config}
    resolved, unresolved = module.classify(raw, prior or previous, manifest, [])
    assert bool(resolved) == expected and bool(unresolved) != expected, name
    passed.append(name)


case('identical_vendor_content_reuses_prior_classification', known, True)
for field, value in [('sha256', 'c' * 64), ('path', 'usr/share/doc/new/license'), ('flags', ['possible_test_data']), ('size', 124), ('text_match_counts', {'email': 2})]:
    case('vendor_changed_' + field + '_requires_review', {**known, field: value}, False)
weight = {**known, 'path': 'code/package/models/llm/model.safetensors', 'scope': 'code', 'sha256': 'b' * 64,
          'size': 16, 'flags': ['possible_model_weights'], 'text_match_counts': {}}
case('declared_exact_weight_is_accounted', weight, True)
case('unlisted_weight_rejected', {**weight, 'sha256': 'c' * 64}, False)
case('weight_with_text_match_requires_review', {**weight, 'text_match_counts': {'email': 1}}, False)
metadata = {'layer': None, 'path': 'blobs/sha256/config', 'scope': 'image_configuration', 'flags': [], 'text_match_counts': {'email': 1}}
prior_config = {'candidates': [metadata], 'image_config': config}
case('unchanged_vendor_metadata_literals_are_accounted', metadata, True, prior=prior_config)
case('new_metadata_literal_requires_review', metadata, False, prior=prior_config, config_override={'author': 'other@example.org'})
case('application_text_match_requires_review', {**known, 'path': 'code/package/src/new.py', 'scope': 'code'}, False)
try:
    module.classify({'candidates': [known], 'image_config': config}, previous, manifest,
                    [{'fingerprint': 'not-present', 'verdict': 'BENIGN', 'reason': 'stale review', 'evidence': {'dummy': '0' * 64}}])
except AssertionError:
    passed.append('stale_manual_allowlist_rejected')
else:
    raise AssertionError('Stale manual allowlist accepted')
context = repo / 'outputs/release/v27-s3/context-v278/release.json'
before = sha(context)
targets = [repo / 'outputs/handoff/v22/C' / n for n in ('v27C-S3-content-v279.json', 'v27C-S3-final-v279.json')]
assert not any(p.exists() for p in targets)
guards = []
for name, expected in [('s3-content-v279.py', 'AWAIT_EXACT_ARCHIVE_CONTENT_EVIDENCE'),
                       ('s3-final-v279.py', 'AWAIT_EXACT_S3_C4_EVIDENCE')]:
    log = here / (name.removesuffix('.py') + '-missing-prerequisite.log')
    assert not log.exists()
    result = subprocess.run([sys.executable, str(here / name), '--execute'], cwd=repo,
                            capture_output=True, text=True, timeout=30, check=False)
    with log.open('x') as stream:
        stream.write(result.stdout + result.stderr)
    assert result.returncode == 2, name
    record = json.loads(result.stdout)
    assert record['status'] == expected and record['mutated'] is False and not record['ship_approved']
    assert record['missing'] and not any(p.exists() for p in targets) and sha(context) == before
    guards.append({'script': name, 'exit_code': 2, 'status': expected, 'mutated': False, 'log_sha256': sha(log)})
target = repo / 'outputs/handoff/v22/C/v27C-S3-C4-operations-prepared.json'
assert not target.exists()
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'scope': 'Preparation and synthetic refusal boundaries only; real successful archive/content/C4 paths remain unexecuted.',
          'classification_boundary_checks': passed, 'missing_prerequisite_checks': guards,
          'scripts': {name: sha(here / name) for name in ('s3-content-v279.py', 's3-final-v279.py')},
          'context_sha256_before_and_after': before, 'context_unchanged': True,
          'separate_checker': True, 'archive_approved': False, 'ship_approved': False,
          'script_sha256': sha(Path(__file__))}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'verdict': 'GO', 'classification_checks': len(passed), 'missing_prerequisite_checks': len(guards),
                  'scope': report['scope'], 'ship_approved': False}))
