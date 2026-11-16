"""Reuse checked transports with explicit S3 rescue inputs and physical quota guards."""
from pathlib import Path
repo = Path(__file__).resolve().parents[2]
work = repo / 'work/v27'
def derive(source, target, changes):
    value = (work / source).read_text()
    for old, new in changes:
        assert old in value, (source, old)
        value = value.replace(old, new)
    compile(value, target, 'exec')
    with (work / target).open('x') as stream:
        stream.write(value)
derive('s3-dependency-access-v278.py', 's3-rescue-access-v279.py', [
    ("out = root / 'work/v27/s3-dependency-access-v278'", "out = root / 'work/v27/s3-rescue-access-v279'"),
    ("['acc2','acc7','acc4','acc15','acc10']", "['acc4','acc12']"),
    ("['acc4','acc19','acc20',*[f'acc{i}' for i in range(1,22) if i not in (4,13,19,20)]]", "load(root/'outputs/handoff/v22/LANES.json')['lanes']['A']['accounts']"),
    ('FIVE_ACCOUNTS_EXACT_INPUT_READS_VERIFIED', 'TWO_ACCOUNTS_EXACT_INPUT_READS_VERIFIED'),
])
derive('launch-s2-notebook-retry-v279.py', 'launch-s3-rescue-v279.py', [
    ("assert args.job == 'v27b-s2pre-notebook-p0-02'", "assert args.job in {'v27b-s3-p50-p0-03','v27b-s3-p30-p1-03','v27b-s3-notebook-p0-03'}"),
    ('outputs/release/v26-s2-pre/qualification-retry-v279', 'outputs/release/v27-s3/qualification-rescue-v279'),
    ('outputs/release/v26-s2-pre/qualification-preparation-v278', 'outputs/release/v27-s3/qualification-preparation-v278'),
    ("assert account == 'acc14' and account in", "assert account in {'acc4','acc12'} and account in"),
    ('v27C-S2-notebook-retry-plan-v279.json', 'v27C-S3-rescue-plans-v279.json'),
    ('work/v27/s2-dependency-access-v278/complete.json', 'work/v27/s3-rescue-access-v279/complete.json'),
    ('FIVE_ACCOUNTS_EXACT_INPUT_READS_VERIFIED', 'TWO_ACCOUNTS_EXACT_INPUT_READS_VERIFIED'),
    ("    assert evidence['inventory_idle'] and not evidence['inventory_gpu_jobs']\n    assert evidence['gpu_hours_remaining'] >= plan['physical_gpu_hour_cap'] + 1.0\n    evidence['physical_gpu_hours_required_with_reserve'] = plan['physical_gpu_hour_cap'] + 1.0",
     "    active = [c for c in doc['claims'] if c['job'] in evidence['inventory_gpu_jobs']]\n    assert all(c['account'] == account and c['session'] == 'V27' for c in active)\n    physical_reserved = sum(c.get('physical_gpu_hour_cap', 2 * c['gpu_hours_estimate']) for c in active)\n    required = physical_reserved + plan['physical_gpu_hour_cap'] + 1.0\n    assert evidence['gpu_hours_remaining'] >= required\n    evidence['physical_gpu_hours_required_with_reserve'] = required\n    evidence['existing_full_physical_caps_reserved'] = physical_reserved"),
    ('USER-APPROVED v27.9 diagnosed S2 notebook wall-cap retry', 'USER-APPROVED v27.9 bounded S3 queue rescue with unchanged inference'),
    ("'attempt':2", "'attempt':3"),
])
derive('collect-qualification-v278.py', 'collect-qualification-v279.py', [
    ('-0[12]', '-0[123]'),
    ("assert claim['session'] == 'V27'", "assert claim['account'] in load(root/'outputs/handoff/v22/LANES.json')['lanes']['A']['accounts']\nassert claim['session'] == 'V27'"),
])
derive('checker/qualification-v279.py', 'checker/qualification-v279r.py', [
    ('review = load(review_path)',
     "if job in {'v27b-s3-p50-p0-03','v27b-s3-p30-p1-03','v27b-s3-notebook-p0-03'}:\n    review_path = root / 'outputs/handoff/v22/C/v27C-S3-rescue-plans-v279.json'\n    assert load(review_path)['preparation_receipt_sha256'] == sha(root / 'outputs/release/v27-s3/qualification-rescue-v279/receipt.json')\nreview = load(review_path)"),
])
derive('aggregate-qualification-v279.py', 'aggregate-qualification-v279r.py', [
    ('plans_review = load(review_path)',
     "rescue = container / 'qualification-rescue-v279/receipt.json'\nif args.kind == 'S3' and rescue.exists():\n    assert load(rescue)['original_preparation_sha256'] == sha(work / 'receipt.json')\n    preparation_path = rescue\n    review_path = root / 'outputs/handoff/v22/C/v27C-S3-rescue-plans-v279.json'\nplans_review = load(review_path)"),
])
derive('checker/s3-final-v279.py', 'checker/s3-final-v279r.py', [
    ("    jobs = read(release / 'qualification-preparation-v278/receipt.json')['jobs']",
     "    selection_path = REPO / records['parity']['preparation_receipt']\n    assert selection_path in {release / 'qualification-preparation-v278/receipt.json', release / 'qualification-rescue-v279/receipt.json'}\n    assert sha(selection_path) == records['parity']['preparation_receipt_sha256']\n    plan_review_path = REPO / records['parity']['plan_review']\n    assert sha(plan_review_path) == records['parity']['plan_review_sha256']\n    plan_review = read(plan_review_path)\n    assert plan_review['verdict'] == 'GO' and plan_review['preparation_receipt_sha256'] == sha(selection_path)\n    jobs = read(selection_path)['jobs']"),
])
print('Six new operation copies compiled in memory; no GPU or source mutation.')
