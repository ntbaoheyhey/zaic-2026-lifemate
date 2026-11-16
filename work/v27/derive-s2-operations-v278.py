"""Adapt proven S3 transport/checker helpers to explicit S2 immutable inputs."""
from pathlib import Path
root = Path(__file__).resolve().parents[2]
work = root / 'work/v27'
common = [
    ('outputs/release/v27-s3/qualification-preparation-v278', 'outputs/release/v26-s2-pre/qualification-preparation-v278'),
    ('v27C-S3-parity-plans-v278', 'v27C-S2-parity-plans-v278'),
    ('s3-dependency-access-v278', 's2-dependency-access-v278'),
]
def transform(source, target, extra):
    raw = (work / source).read_text()
    for old, new in common + extra:
        if old in raw:
            raw = raw.replace(old, new)
        elif (old, new) in extra:
            raise AssertionError('Expected template text missing: ' + old)
    output = work / target
    assert not output.exists()
    output.write_text(raw)
transform('checker/s3-parity-plans-v278.py', 'checker/s2-parity-plans-v278.py', [
    ('outputs/kaggle/v27b-g1d-first-merge-01/collected/release/release.json', 'outputs/release/v26-s2-pre/weights-export-context/release.json'),
    ('daef9c3fddc2e085b37c000dc8613ac548b63dd4008f23f28fde99da9be1a5e0', 'd21f75e008baa7c99d6357a029349f54740f82ef464e16cf9dde7ca17955dabd'),
    ('outputs/public/v26a-g1d-first-public-01.score.json', 'outputs/public/v26d-f4-public-recovery-03-public.score.json'),
    ("scored['public_score'] == 57.65", "scored['public_score'] == 55.62"),
    ("selected['recover_empty_search'] and selected['date_table']", "selected['recover_empty_search'] and not selected['date_table']"),
    ("f'v27b-s3-{mode}-p{shard}-02'", "f'v27b-s2pre-{mode}-p{shard}-01'"),
])
transform('s3-dependency-access-v278.py', 's2-dependency-access-v278.py', [
    ("['acc2','acc7','acc4','acc15','acc10']", "['acc3','acc19','acc11','acc12','acc14']"),
])
transform('launch-s3-parity-v278.py', 'launch-s2-parity-v278.py', [
    ("'attempt':2", "'attempt':1"),
    ("USER-APPROVED v27 V7 S3 qualification", "USER-APPROVED v27 V7 S2-pre qualification"),
])
transform('launch-s3-queue-v278.py', 'launch-s2-queue-v278.py', [
    ('launch-s3-parity-v278.py', 'launch-s2-parity-v278.py'),
])
print('Four S2 operation files created; py_compile and independent plan check are required before access or launches.')
