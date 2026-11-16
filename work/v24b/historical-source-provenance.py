"""Bind original LLM source versions to already hashed allowed-corpus witnesses."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from kaggle_common import BUS, atomic_json, load, now, sha

sys.path.insert(0, str(Path('../c-asr/scripts').resolve()))
from c_asr_common import normalized_text


def norm(text):
    return ' ' + normalized_text(re.sub(
        r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m[1], 16)), text)) + ' '


ancestry_path = BUS / 'A-source-provenance/historical-source-git-ancestry.json'
ancestry = load(ancestry_path)
review_path = Path(ancestry['review_receipt'])
assert sha(review_path) == ancestry['review_receipt_sha256']
review = load(review_path)
blocked = [row for row in review['files'] if row['listening_note_violations']]
assert len(blocked) == ancestry['blocked_stage_files'] == 70
merge_path = BUS / 'v24B-s1-merge-source-provenance.json'
merge = load(merge_path)
index = {item['normalized_phrase_sha256']: item
         for row in merge['files'] for item in row['matched_phrases']}
denylist = BUS / 'C/analysis-public/user-listening-denylist.json'
assert sha(denylist) == merge['denylist_sha256']
phrases = {normalized_text(value) for value in load(denylist)['phrases']}
for asset in merge['allowed_corpus_files']:
    assert sha(Path.home() / 'Downloads/train+public_test' / asset['path_relative_to_data_root']) == asset['sha256']

entries = []
covered = set()
for entry in ancestry['entries']:
    raw = subprocess.check_output(['git', 'cat-file', 'blob', entry['git_blob']])
    assert hashlib.sha256(raw).hexdigest() == entry['sha256']
    versions = entry['matching_historical_commits']
    assert versions
    for version in versions:
        assert subprocess.check_output(['git', 'show',
            version['commit'] + ':' + entry['relative_path']]) == raw
    hits = {phrase for phrase in phrases if ' ' + phrase + ' ' in norm(raw.decode())}
    hashes = sorted(hashlib.sha256(p.encode()).hexdigest() for p in hits)
    assert hashes and all(pin in index for pin in hashes)
    occurrences = []
    for row in blocked:
        relative = row['path'].split('/stages/', 1)[1]
        stage, path = relative.split('/', 1)
        if stage in entry['stages'] and path == entry['relative_path']:
            assert row['sha256'] == entry['sha256']
            assert row['listening_note_phrases'] == len(hashes)
            assert row['public_ids'] == row['exclusive_sixgrams'] == row['listening_note_exclusive_phrases'] == 0
            covered.add(row['path'])
            occurrences.append({'stage': stage, 'original_scan_path': row['path']})
    assert len(occurrences) == len(entry['stages'])
    entries.append({**entry, 'stage_occurrences_verified': occurrences,
                    'matched_phrase_hashes': hashes,
                    'allowed_corpus_witnesses': {pin: index[pin]['allowed_corpus_witnesses'] for pin in hashes}})

assert len(entries) == 11 and len(covered) == 70
target = BUS / 'v24B-s1-historical-source-provenance.json'
assert not target.exists(), 'Preserve existing provenance evidence'
report = {'time': now().isoformat(), 'status': 'EXACT_HISTORICAL_GIT_BYTES_WITH_ALLOWED_CORPUS_WITNESSES',
          'ancestry_receipt': str(ancestry_path), 'ancestry_sha256': sha(ancestry_path),
          'strict_scan_receipt': str(review_path), 'strict_scan_sha256': sha(review_path),
          'allowed_corpus_receipt': str(merge_path), 'allowed_corpus_receipt_sha256': sha(merge_path),
          'source_versions': 11, 'stage_files': 70, 'entries': entries,
          'source_bytes_changed': False, 'scanner_changed': False, 'source_clearance': False,
          'raw_phrases_exported': False, 'training_inputs_modified': False,
          'scope': 'Independent binding of all70 strict source findings to the11 original Git versions '
                   'and pre-existing allowed-corpus hash witnesses. No public request/transcript is '
                   'a data source, no source bytes are rewritten, and no strict-scan pass is inferred. '
                   'C retains its independent provenance decision.'}
atomic_json(target, report)
print(json.dumps({'receipt': str(target), 'sha256': sha(target), 'source_versions': 11,
                  'stage_files': 70, 'source_clearance': False}), flush=True)
