"""Adapt proven operational helpers to the separately checked notebook retry."""
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
work = repo / 'work/v27'

def derive(source, target, changes):
    value = (work / source).read_text()
    for old, new in changes:
        assert value.count(old) == 1, (source, old)
        value = value.replace(old, new)
    compile(value, target, 'exec')
    with (work / target).open('x') as stream:
        stream.write(value)

derive('launch-s2-parity-v278.py', 'launch-s2-notebook-retry-v279.py', [
    ("work=root/'outputs/release/v26-s2-pre/qualification-preparation-v278'",
     "assert args.job == 'v27b-s2pre-notebook-p0-02'\nwork=root/'outputs/release/v26-s2-pre/qualification-retry-v279'\noriginal=root/'outputs/release/v26-s2-pre/qualification-preparation-v278'"),
    ("job,account=item['job'],item['account']", "job,account=item['job'],item['account']\nassert account == 'acc14' and account in load(bus/'LANES.json')['lanes']['A']['accounts']"),
    ("source=load(work/'source/release.json')", "source=load(original/'source/release.json')"),
    ("v27C-S2-parity-plans-v278.json", "v27C-S2-notebook-retry-plan-v279.json"),
    ("sha(work/'source/release.json')", "sha(original/'source/release.json')"),
    ("access['preparation_receipt_sha256']==sha(work/'receipt.json')", "access['preparation_receipt_sha256']==sha(original/'receipt.json')==receipt['original_preparation_sha256']"),
    ("    stamp=now()", "    assert evidence['inventory_idle'] and not evidence['inventory_gpu_jobs']\n    assert evidence['gpu_hours_remaining'] >= plan['physical_gpu_hour_cap'] + 1.0\n    evidence['physical_gpu_hours_required_with_reserve'] = plan['physical_gpu_hour_cap'] + 1.0\n    stamp=now()"),
    ("'gpu_hours_estimate':item['wall_cap_hours']", "'physical_gpu_hour_cap':plan['physical_gpu_hour_cap'],'gpu_hours_estimate':item['wall_cap_hours']"),
    ("'attempt':1", "'attempt':2"),
    ("'authorization':'USER-APPROVED v27 V7 S2-pre qualification'", "'authorization':'USER-APPROVED v27.9 diagnosed S2 notebook wall-cap retry'"),
])
derive('checker/qualification-v278.py', 'checker/qualification-v279.py', [
    ("review = load(root / f'outputs/handoff/v22/C/v27C-{kind}-parity-plans-v278.json')",
     "review_path = root / f'outputs/handoff/v22/C/v27C-{kind}-parity-plans-v278.json'\nif job == 'v27b-s2pre-notebook-p0-02':\n    review_path = root / 'outputs/handoff/v22/C/v27C-S2-notebook-retry-plan-v279.json'\n    assert load(review_path)['preparation_receipt_sha256'] == sha(root / 'outputs/release/v26-s2-pre/qualification-retry-v279/receipt.json')\nreview = load(review_path)"),
])
derive('aggregate-qualification-v278.py', 'aggregate-qualification-v279.py', [
    ("plans_review = load(root / f'outputs/handoff/v22/C/v27C-{args.kind}-parity-plans-v278.json')",
     "preparation_path = work / 'receipt.json'\nreview_path = root / f'outputs/handoff/v22/C/v27C-{args.kind}-parity-plans-v278.json'\nretry = container / 'qualification-retry-v279/receipt.json'\nif args.kind == 'S2' and retry.exists():\n    assert load(retry)['original_preparation_sha256'] == sha(preparation_path)\n    preparation_path = retry\n    review_path = root / 'outputs/handoff/v22/C/v27C-S2-notebook-retry-plan-v279.json'\nplans_review = load(review_path)\nassert plans_review['preparation_receipt_sha256'] == sha(preparation_path)"),
    ("for item in load(work / 'receipt.json')['jobs']:", "for item in load(preparation_path)['jobs']:"),
    ("'kind': args.kind, 'source_commit': release['source_commit']", "'preparation_receipt': str(preparation_path.relative_to(root)), 'preparation_receipt_sha256': sha(preparation_path),\n    'plan_review': str(review_path.relative_to(root)), 'plan_review_sha256': sha(review_path),\n    'kind': args.kind, 'source_commit': release['source_commit']"),
])
print('Three operation copies created; originals preserved; compile and separate review before launch.')
