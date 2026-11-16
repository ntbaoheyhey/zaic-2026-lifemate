"""Deliver existing full public predictions at the user's explicit request."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
C = ROOT / 'outputs/handoff/v22/C'
OUT = ROOT / 'outputs/public/v28.1-remaining'
BUNDLE = OUT / 'lifemate-remaining-public-20261116.zip'
AUTHORITY = HERE / 'remaining-public-user-request.json'
sys.path[:0] = [str(ROOT / '.worktrees/ship/scripts'), str(ROOT / '.worktrees/ship/src')]
from lifemate.data import load_runtime
from v24_release_parity import read_rows, same_prediction

FIELDS = ('id', 'tool_calls', 'state_hash')
LOAD = lambda p: json.loads(p.read_text())
SHA = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
STAMP = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
SPECS = [
    ('22-s82-p30.jsonl', 's82', 'p30', 'Production 30-second output; the s82 full-parity verdict is NO-GO.'),
    ('23-c720-p30.jsonl', 'c720', 'p30', 'Production 30-second output of the selected final model; this exact file has no public score yet.'),
    ('24-s81-p30.jsonl', 's81', 'p30', 'Production 30-second output; the s81 full-parity verdict is NO-GO.'),
    ('25-s83-p30.jsonl', 's83', 'p30', 'Production 30-second output; the s83 full-parity verdict is NO-GO.'),
    ('26-s81-p50.jsonl', 's81', 'p50', '50-second parity output; 633/634 predictions match its scored reference; full parity NO-GO.'),
    ('27-s83-p50.jsonl', 's83', 'p50', '50-second parity output; 633/634 predictions match its scored reference; full parity NO-GO.'),
    ('28-s82-p50.jsonl', 's82', 'p50', 'Known failed P50 run: 56 model_unavailable rows after restart exhaustion; full parity NO-GO.'),
    ('13-soup-g1d-first-c1440.jsonl', 'file13', 'p50', 'Previously held for 623/634 final states matching scored file10; raw/kit GO, old delivery policy NO-GO.'),
]
REFERENCES = {
    's81': ('outputs/public/v28.1-mon/19-s81-c720-c1080.jsonl', 58.18),
    's82': ('outputs/public/v28.1-mon/20-s82-c720-final.jsonl', 59.02),
    's83': ('outputs/public/v28.1-mon/21-s83-four-checkpoints.jsonl', 58.36),
    'c720': ('outputs/public/v28-final/18-c720-final-parity.jsonl', 58.33),
    'file13': ('outputs/public/v27.9-nop-tiep/10-soup-g1d-first-final.jsonl', 57.95),
}


def normalize(rows):
    assert len(rows) == 634 and len({r['id'] for r in rows}) == 634
    assert all(set(r) in (set(FIELDS), set(FIELDS) | {'time'}) for r in rows)
    return [{k: r[k] for k in FIELDS} for r in rows]


def encoded(rows):
    return ''.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n' for r in rows).encode()


def source(key, mode, independent):
    pins = {}
    if key == 'file13':
        rp = C / 'v27C-v27lb-soup-g1d-first-c1440-public-01-delivery-v279-r01.json'
        review = LOAD(rp)
        assert review['verdict'] == 'GO' and review['separate_checker']
        assert review['delivery_verdict'] == 'NO-GO'
        assert review['kit_validation']['kit_validation_exit'] == 0
        path = ROOT / review['file']
        assert SHA(path) == review['sha256']
        pins[str(rp.relative_to(ROOT))] = SHA(rp)
        pins[str(path.relative_to(ROOT))] = SHA(path)
        return normalize(read_rows(path, timed=False)), pins, 'NOT_QUALIFIED_FOR_SHIPPING'
    rp = C / ('v27C-c720-full-parity-v28.json' if key == 'c720' else f'v27C-{key}-full-parity-v281.json')
    review = LOAD(rp)
    assert review['separate_checker'] and review['verdict'] in ('GO', 'NO-GO')
    report_path = ROOT / review['parity_report']
    assert SHA(report_path) == review['parity_sha256']
    report = LOAD(report_path)
    path = report_path.parent / (mode + '.jsonl')
    assert SHA(path) == report['files_sha256'][mode]
    assert report['kit_validation'][mode]['exit_code'] == 0
    pins.update({str(p.relative_to(ROOT)): SHA(p) for p in (rp, report_path, path)})
    rows = read_rows(path, timed=True)
    if independent:
        shards = []
        raw_bytes = []
        for shard in (0, 1):
            job = f'v27b-{key}-{mode}-p{shard}-01'
            base = ROOT / 'outputs/kaggle' / job / 'collected'
            raw_path = base / 'submission.jsonl'
            collection_path = base / 'collection.json'
            raw_review_path = C / (f'v27C-{job}.json' if key == 'c720' else f'v27C-{job}-raw-v281.json')
            raw_review = LOAD(raw_review_path)
            collection = LOAD(collection_path)
            assert raw_review['verdict'] == 'GO' and raw_review['separate_checker']
            assert raw_review['collection_sha256'] == SHA(collection_path)
            assert raw_review['prediction_sha256'] == SHA(raw_path) == collection['files_sha256']['submission.jsonl']
            assert collection['remote_status'] == 'COMPLETE'
            if key != 'c720':
                assert review['raw_evidence'][job]['raw_checker_sha256'] == SHA(raw_review_path)
            shards.extend(read_rows(raw_path, timed=True))
            raw_bytes.append(raw_path.read_bytes())
        assert b''.join(raw_bytes) == path.read_bytes()
        assert shards == rows
        rows = shards
    return normalize(rows), pins, review['verdict']


def validate(rows, target, label):
    kit = Path.home() / 'Downloads/train+public_test'
    runtime = load_runtime(kit, 'public_test')
    calls = 0
    for row in rows:
        env = runtime.ToolEnv('public_test', row['id'], root=kit)
        for call in row['tool_calls']:
            env.call(call['name'], call['arguments'])
            calls += 1
        assert env.get_tool_calls() == row['tool_calls']
        assert env.get_state_hash() == row['state_hash']
    run = subprocess.run([sys.executable, '-m', 'zaic_tools', '--split', 'public_test', '--root', str(kit), '--validate', str(target)],
                         cwd=kit / 'public_test', capture_output=True, text=True, timeout=120)
    log = HERE / 'remaining-public-logs' / f'{target.stem}-{label}.log'
    log.parent.mkdir(exist_ok=True)
    with log.open('x') as f:
        f.write(run.stdout + run.stderr)
    assert run.returncode == 0, f'Kit validation failed; retain {log}'
    return {'samples': 634, 'actual_calls_reexecuted': calls, 'all_state_hashes_reexecuted': True,
            'kit_exit_code': run.returncode, 'kit_log': str(log.relative_to(ROOT)), 'kit_log_sha256': SHA(log)}


def documents(files):
    text = '# Remaining public measurements requested by the user\n\n'
    text += 'Submit each JSONL individually. The ZIP is a convenience bundle, not a portal submission file.\n'
    text += 'All eight files have 634 rows. Predictions and IDs are unchanged; only diagnostic time fields were removed.\n'
    text += 'Public scores for these exact files are unreported. Reference scores below belong to other files.\n'
    text += 'The selected Docker archive remains c720. Measurement-copy validation does not override parity/image failures.\n'
    text += 'The 317-row notebook shards are not complete public submissions. The optional s84 jobs never ran.\n'
    text += 'Monday balance is 13/20 before any user-confirmed submission of these files; no slot has been charged by this handoff.\n\n'
    text += '| File | Purpose and retained limitations | Reference public | Identical predictions to reference | SHA256 |\n|---|---|---:|---:|---|\n'
    for f in files:
        text += f"| [{f['name']}]({f['name']}) | {f['note']} | {f['reference_public_score']:.5f} | {f['reference_identical']}/634 | `{f['sha256']}` |\n"
    return text


def main(checker=False):
    authority = LOAD(AUTHORITY)
    assert authority['exact_user_text'] == 'đưa mình hết file còn lại để nộp đi, mình thử trước'
    assert authority['measurement_only'] and not authority['new_gpu_launches']
    receipt = C / 'v27C-v281-remaining-public.json' if checker else HERE / 'remaining-public-produced.json'
    assert not receipt.exists(), 'Do not replay completed delivery verification'
    if not checker:
        assert not OUT.exists()
        assert shutil.disk_usage(ROOT).free >= 80 * 2**30
        OUT.mkdir()
    files, validations = [], []
    reference_ids = [r['id'] for r in read_rows(ROOT / REFERENCES['c720'][0], timed=False)]
    for name, key, mode, note in SPECS:
        rows, pins, parity = source(key, mode, checker)
        assert [r['id'] for r in rows] == reference_ids
        target = OUT / name
        data = encoded(rows)
        if checker:
            assert target.read_bytes() == data
        else:
            with target.open('xb') as f:
                f.write(data)
        ref_path, ref_score = REFERENCES[key]
        refs = read_rows(ROOT / ref_path, timed=False)
        exact = sum(same_prediction(a, b) for a, b in zip(rows, refs, strict=True))
        assert exact < 634, 'A prediction-identical scored file does not need another submission'
        files.append({'name': name, 'candidate': key, 'mode': mode, 'file': str(target.relative_to(ROOT)),
                      'sha256': SHA(target), 'bytes': len(data), 'samples': 634, 'note': note,
                      'reference_file': ref_path, 'reference_public_score': ref_score, 'reference_identical': exact,
                      'reference_sha256': SHA(ROOT / ref_path), 'source_sha256': pins, 'source_full_parity': parity,
                      'public_score': None, 'submitted': False, 'budget_debit': 0, 'image_approval': False})
        validations.append({'name': name, **validate(rows, target, 'checker' if checker else 'producer')})
        print(json.dumps({'file': name, 'samples': 634, 'reference_identical': exact, 'separate_checker': checker}), flush=True)
    manifest = {'authority_sha256': SHA(AUTHORITY), 'scope': 'Eight existing complete measurements; no model-shipping approval', 'files': files}
    contents = {'README.md': documents(files).encode(),
                'SHA256SUMS.txt': ''.join(f"{f['sha256']}  {f['name']}\n" for f in files).encode(),
                'manifest.json': (json.dumps(manifest, indent=2, ensure_ascii=False) + '\n').encode()}
    for name, data in contents.items():
        path = OUT / name
        if checker:
            assert path.read_bytes() == data
        else:
            with path.open('xb') as f:
                f.write(data)
    names = [f['name'] for f in files] + list(contents)
    if checker:
        with zipfile.ZipFile(BUNDLE) as z:
            assert set(z.namelist()) == set(names) and len(z.namelist()) == len(names)
            assert z.testzip() is None
            assert all(z.read(name) == (OUT / name).read_bytes() for name in names)
    else:
        with zipfile.ZipFile(BUNDLE, 'x', compression=zipfile.ZIP_DEFLATED) as z:
            for name in names:
                z.write(OUT / name, arcname=name)
    report = {'time': STAMP(), 'verdict': 'GO' if checker else 'PRODUCED_AWAIT_CHECKER', 'separate_checker': checker,
              'producer_metrics_read': False, 'scope': manifest['scope'], 'authority_sha256': SHA(AUTHORITY),
              'files': files, 'validations': validations, 'bundle': str(BUNDLE.relative_to(ROOT)),
              'bundle_sha256': SHA(BUNDLE), 'bundle_bytes': BUNDLE.stat().st_size, 'budget_debit': 0,
              'public_score_inferred': False, 'image_approval': False}
    with receipt.open('x') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write('\n')
    print(json.dumps({'verdict': report['verdict'], 'files': len(files), 'bundle': report['bundle'], 'bytes': report['bundle_bytes']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checker', action='store_true')
    main(parser.parse_args().checker)
