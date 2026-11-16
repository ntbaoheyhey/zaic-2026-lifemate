"""Derive c720-only collection and parity tools; preserve all historical scripts."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
folder = root / 'work/v27'
sources = {}
outputs = {}

def read(name):
    path = folder / name
    sources[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return path.read_text()

def replace(raw, before, after):
    assert raw.count(before) == 1, before
    return raw.replace(before, after)

def save(name, raw):
    path = folder / name
    with path.open('x') as stream:
        stream.write(raw)
    outputs[name] = hashlib.sha256(path.read_bytes()).hexdigest()

jobs = "{'v27b-c720-p50-p0-01', 'v27b-c720-p50-p1-01', 'v27b-c720-p30-p0-01', 'v27b-c720-p30-p1-01', 'v27b-c720-notebook-p0-01'}"
raw = read('collect-qualification-v279.py')
raw = raw.replace('terminal S3/S2 qualification', 'terminal c720 qualification').replace('import re\n', '')
raw = replace(raw, "assert re.fullmatch(r'v27b-(s3|s2pre)-(p50|p30|notebook)-p[01]-0[123]', job)", 'assert job in ' + jobs)
raw = replace(raw, "api = authenticate(root, claim['account'])", "assert not out.exists(), 'Preserve partial collections; diagnose before a continuation'\nreview = load(root / 'outputs/handoff/v22/C/v27C-c720-parity-plans-v279.json')\nassert review['verdict'] == 'GO'\nchecked = next(row for row in review['jobs'] if row['job'] == job)\nassert sha(launch / 'plan.local.json') == checked['plan_sha256']\nassert sha(launch / 'kernel/notebook.ipynb') == checked['notebook_sha256']\nlaunch_review = load(root / f'outputs/handoff/v22/C/v27C-{job}-launch-v279.json')\nassert launch_review['verdict'] == 'GO' and launch_review['separate_checker']\napi = authenticate(root, claim['account'])")
save('collect-c720-v279.py', raw)

raw = read('checker/qualification-v279s.py')
start = raw.index("assert job.startswith(('v27b-s3-', 'v27b-s2pre-'))")
end = raw.index('review = load(review_path)', start)
raw = raw[:start] + 'assert job in ' + jobs + "\nwork = root / 'outputs/release/v27-g1d-c720/qualification-v279'\nreview_path = root / 'outputs/handoff/v22/C/v27C-c720-parity-plans-v279.json'\n" + raw[end:]
raw = replace(raw, "assert review['verdict'] == 'GO'", "assert review['verdict'] == 'GO' and review['separate_checker']\nassert review['preparation_receipt_sha256'] == sha(work / 'receipt.json')\nassert review['source_release_sha256'] == sha(work / 'source/release.json')")
raw = replace(raw, "assert record['notebook_version'] == 1", "assert record['notebook_version'] == 1 and record['job'] == job\nlaunch_review = load(root / f'outputs/handoff/v22/C/v27C-{job}-launch-v279.json')\nassert launch_review['verdict'] == 'GO' and launch_review['separate_checker']")
raw = replace(raw, "reference = root / ('work/v27/public/v26a-g1d-first-public-01/public.jsonl' if kind == 'S3' else 'outputs/public/v26d-f4-public-recovery-03-public.jsonl')", "reference = root / 'outputs/public/v27.9-mon/15-g1d-c720.jsonl'\n    assert sha(reference) == '599446b34353a7a5a9941e9ddd232b9e497baad6d548b01a33637f4c50c6718a'")
save('checker/c720-qualification-v279.py', raw)

raw = read('aggregate-qualification-v279s.py')
raw = replace(raw, "parser.add_argument('kind', choices=['S3', 'S2'])\n", '')
raw = replace(raw, "container = root / ('outputs/release/v27-s3' if args.kind == 'S3' else 'outputs/release/v26-s2-pre')", "container = root / 'outputs/release/v27-g1d-c720'")
raw = replace(raw, "work = container / 'qualification-preparation-v278'", "work = container / 'qualification-v279'")
raw = replace(raw, "reference = root / ('work/v27/public/v26a-g1d-first-public-01/public.jsonl' if args.kind == 'S3' else 'outputs/public/v26d-f4-public-recovery-03-public.jsonl')", "reference = root / 'outputs/public/v27.9-mon/15-g1d-c720.jsonl'\nassert sha(reference) == '599446b34353a7a5a9941e9ddd232b9e497baad6d548b01a33637f4c50c6718a'")
start = raw.index("review_path = root / f'outputs/handoff/v22/C/v27C-{args.kind}-parity-plans-v278.json'")
end = raw.index('plans_review = load(review_path)', start)
raw = raw[:start] + "review_path = root / 'outputs/handoff/v22/C/v27C-c720-parity-plans-v279.json'\nassert {row['job'] for row in load(preparation_path)['jobs']} == " + jobs + '\n' + raw[end:]
raw = replace(raw, "assert record['remote_status'] == 'COMPLETE'", "assert record['remote_status'] == 'COMPLETE' and record['job'] == job and record['notebook_version'] == 1\n    raw_check = load(root / f'outputs/handoff/v22/C/v27C-{job}.json')\n    assert raw_check['verdict'] == 'GO' and raw_check['separate_checker']\n    assert raw_check['collection_sha256'] == sha(out / 'collection.json')\n    assert raw_check['qualified_release_sha256'] == sha(source / 'release.json')")
raw = replace(raw, "'parity-evidence-v278-checker' if args.checker else 'parity-evidence-v278'", "'parity-evidence-v279-checker' if args.checker else 'parity-evidence-v279'")
raw = replace(raw, "'verdict': 'GO' if report['status'] == 'PASS' else 'NO-GO'", "'verdict': 'GO' if report['status'] == 'PASS' and timeouts <= 1 and slow <= 70 else 'NO-GO'")
raw = replace(raw, "'kind': args.kind", "'kind': 'C720'")
raw = replace(raw, "root / f'outputs/handoff/v22/C/v27C-{args.kind}-full-parity-v278.json'", "root / 'outputs/handoff/v22/C/v27C-c720-full-parity-v279.json'")
save('aggregate-c720-v279.py', raw)

record = {'source_files_sha256': sources, 'output_files_sha256': outputs,
    'scope': 'Candidate-specific copies; exact five original launches; no raw outputs collected or GPU results approved.'}
with (folder / 'c720-completion-tools-v279.json').open('x') as stream:
    json.dump(record, stream, indent=2)
print(json.dumps(record))
