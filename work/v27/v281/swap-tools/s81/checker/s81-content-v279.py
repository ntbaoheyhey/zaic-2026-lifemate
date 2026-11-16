"""Classify exact s81 archive matches; reuse only byte-identical vendor evidence."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[6]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s81', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from archive_config_v279 import bound_config

REPO = Path(__file__).resolve().parents[6]
EMAIL = re.compile(rb'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}')


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def fingerprint(row):
    keys = ('path', 'sha256', 'size', 'scope', 'flags', 'text_match_counts')
    value = {key: row.get(key) for key in keys}
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def classify(raw, previous, manifest, manual_rows):
    vendors = {fingerprint(r) for r in previous['candidates'] if r['scope'] == 'system_or_vendor'}
    weights = {
        ('code/package/models/' + component + '/' + name, pin, model['files_bytes'][name])
        for component, model in manifest['models'].items()
        for name, pin in model['files_sha256'].items()
    }
    previous_config = [r for r in previous['candidates'] if r['scope'] == 'image_configuration']
    old_emails = Counter(EMAIL.findall(json.dumps(previous['image_config'], sort_keys=True).encode()))
    new_emails = Counter(EMAIL.findall(json.dumps(raw['image_config'], sort_keys=True).encode()))
    reviewed = {r['fingerprint']: r for r in manual_rows}
    assert len(reviewed) == len(manual_rows), 'Duplicate manual classification'
    resolved, unresolved = [], []
    used_manual = set()
    for candidate in raw['candidates']:
        pin = fingerprint(candidate)
        decision = None
        if candidate['scope'] == 'system_or_vendor' and pin in vendors:
            decision = 'Hash-identical vendor file; prior retained content classification applies'
        elif (candidate['scope'] == 'code'
              and candidate['flags'] == ['possible_model_weights']
              and not candidate['text_match_counts']
              and (candidate['path'], candidate['sha256'], candidate['size']) in weights):
            decision = 'Exact declared model payload, independently hashed from archive'
        elif (candidate['scope'] == 'image_configuration' and not candidate['flags']
              and set(candidate['text_match_counts']) == {'email'}
              and len(previous_config) == 1
              and candidate['text_match_counts'] == previous_config[0]['text_match_counts']
              and old_emails == new_emails and bool(old_emails)
              and sum(old_emails.values()) == previous_config[0]['text_match_counts']['email']
              and sum(new_emails.values()) == candidate['text_match_counts']['email']
              and candidate['path'] == raw['manifest']['Config']
              and previous_config[0]['path'] == previous['manifest']['Config']):
            decision = 'Image metadata has exactly the prior ordinary vendor email literals'
        elif pin in reviewed:
            item = reviewed[pin]
            assert item['verdict'] == 'BENIGN' and item['reason'].strip() and item['evidence']
            decision = item['reason']
            used_manual.add(pin)
        item = {'fingerprint': pin, 'path': candidate['path'], 'layer': candidate['layer'],
                'sha256': candidate.get('sha256'), 'scope': candidate['scope'],
                'flags': candidate['flags'], 'text_match_counts': candidate['text_match_counts']}
        if decision:
            resolved.append({**item, 'classification': decision})
        else:
            unresolved.append(item)
    assert used_manual == set(reviewed), 'Unused manual classification; no broad allowlist'
    return resolved, unresolved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--manual-review', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    bus = REPO / 'outputs/handoff/v22/C'
    context = REPO / 'outputs/release/v28-s81/context-v279'
    required = [bus / 'v27C-s81-tar-independent-raw.json', bus / 'v27C-s81-k3-import-v279.json',
                bus / 'v27C-s81-static-v279.json', bus / 'v27C-S1b-archive.json',
                bus / 'analysis-public/v27C-S1b-tar-independent-raw.json',
                bus / 'v26B-s1-tar-final-review.json', bus / 'v26B-s1-tar-candidate-classification.json']
    config_paths = [REPO / 'work/v27/archive-config-v279/s81-config.json', REPO / 'work/v27/archive-config-v279/S1b-config.json']
    missing = [str(p.relative_to(REPO)) for p in required + config_paths if not p.exists()]
    if missing:
        print(json.dumps({'status': 'AWAIT_EXACT_ARCHIVE_CONTENT_EVIDENCE', 'missing': missing,
                          'mutated': False, 'ship_approved': False}))
        return 2 if args.execute else 0
    if not args.execute:
        print(json.dumps({'status': 'READY_FOR_CONTENT_CLASSIFICATION', 'mutated': False, 'ship_approved': False}))
        return 0
    target = (args.output or bus / 'v27C-s81-content-v279.json').resolve()
    assert target.is_relative_to(bus) and not target.exists(), 'Preserve earlier content review'
    raw, imported, static, s1b, prior, s1, classification = [load(p) for p in required]
    config_path = REPO / 'work/v27/archive-config-v279/s81-config.json'
    prior_config_path = REPO / 'work/v27/archive-config-v279/S1b-config.json'
    raw = {**raw, 'image_config': bound_config(config_path, raw)}
    prior = {**prior, 'image_config': bound_config(prior_config_path, prior)}
    assert imported['archive_config_sha256'] == sha(config_path)
    assert imported['verdict'] == static['verdict'] == s1b['verdict'] == 'GO'
    assert imported['raw_scan_sha256'] == sha(required[0])
    assert s1b['raw_report_sha256'] == sha(required[4])
    assert s1b['prior_classification_sha256'] == sha(required[5])
    prior_binding = s1['gates']['image_content_audit']['classification']
    assert (REPO / prior_binding['path']).resolve() == required[6] and prior_binding['sha256'] == sha(required[6])
    assert s1['status'] == 'GO' and s1['gates']['image_content_audit']['unresolved_candidates'] == 0
    assert classification['status'] == 'ALL_CANDIDATES_RESOLVED' and s1b['unresolved_candidates'] == 0
    assert raw['scan_library_sha256'] == prior['scan_library_sha256']
    assert imported['sha256'] == raw['sha256'] and imported['md5'] == raw['md5']
    assert imported['image_id'] == raw['expected_live_image_id'] == static['image_id']
    assert imported['release_sha256'] == raw['release_sha256'] == static['release_sha256'] == sha(context / 'release.json')
    assert raw['checksums_match'] and raw['gzip_crc'] == 'PASS' and raw['release_file_matches']
    assert all(r['pass'] for r in raw['weights'].values()) and all(r['pass'] for r in raw['source_checks'].values())
    assert not any(raw[key] for key in ('extra_application_files', 'missing_application_files', 'unlisted_model_weights', 'unrecognized_blobs'))
    final = raw['final_files']
    assert final['code']['type'] == 'directory'
    assert not [name for name, entry in final.items() if name.startswith('code/') and entry['type'] == 'symlink']
    manual_rows = []
    evidence = {str(p.relative_to(REPO)): sha(p) for p in required}
    evidence.update({str(p.relative_to(REPO)): sha(p) for p in (config_path, prior_config_path)})
    if args.manual_review:
        manual_path = args.manual_review.resolve()
        assert manual_path.is_relative_to(bus)
        manual = load(manual_path)
        assert manual['raw_report_sha256'] == sha(required[0]) and manual['archive_sha256'] == raw['sha256']
        for row in manual['rows']:
            for name, pin in row['evidence'].items():
                path = (REPO / name).resolve()
                assert path.is_relative_to(REPO) and sha(path) == pin
                evidence[name] = pin
        manual_rows = manual['rows']
        evidence[str(manual_path.relative_to(REPO))] = sha(manual_path)
    resolved, unresolved = classify(raw, prior, load(context / 'release.json'), manual_rows)
    report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
              'verdict': 'GO' if not unresolved else 'NO-GO',
              'scope': 'Exact archive content classification only; final C4 still required.',
              'archive': raw['archive'], 'md5': raw['md5'], 'sha256': raw['sha256'],
              'image_id': imported['image_id'], 'release_sha256': imported['release_sha256'],
              'raw_report_sha256': sha(required[0]), 'resolved_count': len(resolved),
              'unresolved_count': len(unresolved), 'resolved': resolved, 'unresolved': unresolved,
              'all_layer_versions_reviewed': True, 'code_is_real_directory': True,
              'symlinks_under_code': 0, 'evidence': evidence,
              'script_sha256': sha(Path(__file__)), 'separate_checker': True, 'ship_approved': False}
    with target.open('x') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps({k: report[k] for k in ('verdict', 'resolved_count', 'unresolved_count', 'md5', 'ship_approved')}))
    return 0 if not unresolved else 2


if __name__ == '__main__':
    raise SystemExit(main())
