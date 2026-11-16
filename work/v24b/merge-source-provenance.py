"""Provide hash-only provenance for C's unchanged strict source review."""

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
    decoded = re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m[1], 16)), text)
    return ' ' + normalized_text(decoded) + ' '


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def leaves(obj, path=()):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            yield from leaves(value, (*path, index))
    elif isinstance(obj, dict):
        for key, value in obj.items():
            yield from leaves(value, (*path, key))


def git(*args):
    return subprocess.check_output(['git', *args])


review_path = BUS / 'C/reproduction-dossier/receipts/merge-source-verification.json'
review = load(review_path)
assert review['files_verified'] == 475 and len(review['blocked_files']) == 22
head = review['source_commit']
snapshot = BUS / 'v24B-s1-merge-source'
denylist = BUS / 'C/analysis-public/user-listening-denylist.json'
phrases = {normalized_text(v) for v in load(denylist)['phrases']}
assert '' not in phrases
matched = set()
originals = {}
for row in review['blocked_files']:
    path = snapshot / row['path']
    assert sha(path) == row['sha256']
    raw = path.read_bytes()
    original = row['path'].removeprefix('package/')
    assert git('show', f'{head}:{original}') == raw
    hits = {p for p in phrases if ' ' + p + ' ' in norm(raw.decode())}
    assert len(hits) == row['listening_note_phrases']
    assert row['public_ids'] == row['exclusive_sixgrams'] == row['listening_note_exclusive_phrases'] == 0
    originals[original] = (row, hits)
    matched.update(hits)

# Raw denylist phrases and data values never leave memory. Export only hashes,
# file pins, source line numbers, and JSON locations within allowed corpora.
data = Path.home() / 'Downloads/train+public_test'
sources = [
    ('train/train.jsonl', 'training_examples'),
    ('train/train_tools_catalog.json', 'training_tool_schema'),
    ('public_test/public_test_tools_catalog.json', 'published_tool_schema_only'),
]
witnesses = {p: [] for p in matched}
assets = []
for relative, kind in sources:
    source = data / relative
    if source.suffix == '.jsonl':
        objects = [json.loads(line) for line in source.read_text().splitlines() if line.strip()]
    else:
        objects = [json.loads(source.read_text())]
    assets.append({'path_relative_to_data_root': relative, 'kind': kind, 'sha256': sha(source)})
    seen = set()
    for obj_index, obj in enumerate(objects):
        for location, value in leaves(obj):
            normalized = norm(value)
            for phrase in matched - seen:
                if ' ' + phrase + ' ' in normalized:
                    witnesses[phrase].append({'asset': relative, 'object_index': obj_index,
                                             'json_location': list(location),
                                             'value_sha256': digest(value)})
                    seen.add(phrase)
        if len(seen) == len(matched):
            break
assert all(witnesses.values()), 'Every overlap needs an allowed-corpus witness'

files = []
for original, (row, hits) in originals.items():
    history = git('log', '--reverse', '--format=%H %aI', head, '--', original).decode().splitlines()
    first = {}
    for version in history:
        commit, author_time = version.split(' ', 1)
        shown = subprocess.run(['git', 'show', f'{commit}:{original}'], capture_output=True)
        if shown.returncode:
            continue
        text = shown.stdout.decode()
        normalized = norm(text)
        for phrase in hits - first.keys():
            if ' ' + phrase + ' ' in normalized:
                lines = [index for index, line in enumerate(text.splitlines(), 1)
                         if ' ' + phrase + ' ' in norm(line)]
                first[phrase] = {'commit': commit, 'author_time': author_time,
                                 'source_blob_sha256': hashlib.sha256(shown.stdout).hexdigest(),
                                 'source_lines': lines,
                                 'allowed_corpus_witnesses': witnesses[phrase]}
        if len(first) == len(hits):
            break
    assert set(first) == hits
    files.append({'path': row['path'], 'sha256': row['sha256'], 'git_path': original,
                  'exact_frozen_commit_match': True,
                  'matched_phrases': [{'normalized_phrase_sha256': digest(p), **first[p]}
                                      for p in sorted(hits, key=digest)]})

target = BUS / 'v24B-s1-merge-source-provenance.json'
assert not target.exists(), 'Preserve previous evidence'
report = {'time': now().isoformat(), 'status': 'ORIGINAL_BYTES_AND_ALLOWED_CORPUS_WITNESSES_VERIFIED',
          'source_commit': head, 'strict_review_receipt': str(review_path),
          'strict_review_sha256': sha(review_path), 'denylist_sha256': sha(denylist),
          'files_verified': len(files), 'distinct_matched_phrases': len(matched),
          'allowed_corpus_files': assets, 'files': files,
          'source_bytes_changed': False, 'scanner_changed': False,
          'strict_scan_verdict_overridden': False, 'source_clearance': False,
          'raw_phrases_exported': False, 'training_inputs_modified': False,
          'scope': 'Exact frozen Git bytes, earliest matching source versions, and hashed '
                   'occurrences in original training data/tool schemas. This proves occurrence '
                   'and chronology, not original author intent. C retains independent source '
                   'review; this evidence does not declare a strict scan pass or a complete dossier.'}
atomic_json(target, report)
print(json.dumps({'receipt': str(target), 'sha256': sha(target), 'files': len(files),
                  'distinct_phrase_hashes': len(matched), 'source_clearance': False}), flush=True)
