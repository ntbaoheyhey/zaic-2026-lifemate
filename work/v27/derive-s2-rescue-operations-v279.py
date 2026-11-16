"""Derive bounded S2 rescue transports and selected-job consumers from inspected copies."""
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
work = repo / 'work/v27'
pending = {}
def derive(source, target, changes):
    value = (work / source).read_text()
    for old, new in changes:
        assert old in value, (source, old)
        value = value.replace(old, new)
    assert not (work / target).exists()
    compile(value, target, 'exec')
    pending[target] = value

derive('s3-rescue-access-v279.py', 's2-rescue-access-v279.py', [
    ('exact S3 input', 'exact S2 input'),
    ('outputs/release/v27-s3', 'outputs/release/v26-s2-pre'),
    ('work/v27/s3-rescue-access-v279', 'work/v27/s2-rescue-access-v279'),
    ("['acc4','acc12']", "['acc11','acc6']"),
])
derive('launch-s3-rescue-v279.py', 'launch-s2-rescue-v279.py', [
    ('prechecked S3 notebook', 'prechecked S2 P50 job'),
    ("{'v27b-s3-p50-p0-03','v27b-s3-p30-p1-03','v27b-s3-notebook-p0-03'}", "{'v27b-s2pre-p50-p0-02','v27b-s2pre-p50-p1-02'}"),
    ('outputs/release/v27-s3', 'outputs/release/v26-s2-pre'),
    ("{'acc4','acc12'}", "{'acc11','acc6'}"),
    ('v27C-S3-rescue-plans-v279.json', 'v27C-S2-rescue-plans-v279.json'),
    ('work/v27/s3-rescue-access-v279', 'work/v27/s2-rescue-access-v279'),
    ('bounded S3 queue rescue', 'bounded S2 queue rescue'),
    ("'attempt':3", "'attempt':2"),
])
derive('checker/s3-rescue-launches-v279.py', 'checker/s2-rescue-launches-v279.py', [
    ('three private rescue', 'two private rescue'),
    ('v27C-S3-rescue', 'v27C-S2-rescue'),
    ('outputs/release/v27-s3', 'outputs/release/v26-s2-pre'),
    ("claim['attempt'] == 3", "claim['attempt'] == 2"),
    ('work/v27/s3-rescue-access-v279', 'work/v27/s2-rescue-access-v279'),
    ("('acc4', 'acc12')", "('acc11', 'acc6')"),
])
derive('checker/qualification-v279r.py', 'checker/qualification-v279s.py', [
    ('review = load(review_path)',
     "if job in {'v27b-s2pre-p50-p0-02', 'v27b-s2pre-p50-p1-02'}:\n    review_path = root / 'outputs/handoff/v22/C/v27C-S2-rescue-plans-v279.json'\n    assert load(review_path)['preparation_receipt_sha256'] == sha(root / 'outputs/release/v26-s2-pre/qualification-rescue-v279/receipt.json')\nreview = load(review_path)"),
])
derive('aggregate-qualification-v279r.py', 'aggregate-qualification-v279s.py', [
    ("if args.kind == 'S3' and rescue.exists():", "if rescue.exists():"),
    ("review_path = root / 'outputs/handoff/v22/C/v27C-S3-rescue-plans-v279.json'", "review_path = root / f'outputs/handoff/v22/C/v27C-{args.kind}-rescue-plans-v279.json'"),
])
for target, value in pending.items():
    with (work / target).open('x') as stream:
        stream.write(value)
print('Five S2 rescue operation copies compiled; no provider action or source change.')
