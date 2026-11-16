"""Prepare c720 CPU3/export and corrected archive checks without executing any."""
import hashlib
import json
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
work = root / 'work/v27'
mapping = [
    ('s2-vm-v279.py', 'c720-vm-v279.py'),
    ('s2-cpu3-v279.py', 'c720-cpu3-v279.py'),
    ('s2-smoke-driver-v279.py', 'c720-smoke-driver-v279.py'),
    ('checker/s2-cpu3-v279.py', 'checker/c720-cpu3-v279.py'),
    ('export-s2-v279.py', 'export-c720-v279.py'),
    ('checker/s2-tar-scan-v279.py', 'checker/c720-tar-scan-v279.py'),
    ('extract-s3-archive-config-v279.py', 'extract-c720-archive-config-v279.py'),
    ('checker/s3-k3-import-v279r.py', 'checker/c720-k3-import-v279.py'),
    ('checker/s3-content-v279r.py', 'checker/c720-content-v279.py'),
    ('checker/s2-final-v279r.py', 'checker/c720-final-v279.py'),
]
common = [
    ('outputs/release/v26-s2-pre', 'outputs/release/v27-g1d-c720'),
    ('outputs/release/v27-s3', 'outputs/release/v27-g1d-c720'),
    ('context-v278', 'context-v279'), ('final-build-v278', 'final-build-v279'),
    ('seal-v278', 'seal-v279'), ('full-parity-v278', 'full-parity-v279'),
    ('final-output-contract-v278', 'final-output-contract-v279'),
    ('qualification-preparation-v278', 'qualification-v279'),
    ('s2-vm-v279.py', 'c720-vm-v279.py'), ('s2-cpu3-v279.py', 'c720-cpu3-v279.py'),
    ('lifemate-v27-s2pre-cpu3', 'lifemate-v27-c720-cpu3'),
    ('zac2026_lifemate_v27_s2pre', 'zac2026_lifemate_v27_c720'),
    ('S2', 'c720'), ('S3', 'c720'),
]
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def replace(raw, before, after):
    assert raw.count(before) == 1, before
    return raw.replace(before, after)

pending, records = {}, []
for original, target in mapping:
    assert not (work / target).exists()
    raw = (work / original).read_text()
    for before, after in common:
        raw = raw.replace(before, after)
    if target == 'checker/c720-final-v279.py':
        for before, after in [
            ('outputs/public/v26d-f4-public-recovery-03-public.jsonl', 'outputs/public/v27.9-mon/15-g1d-c720.jsonl'),
            ('v26d-f4-public-recovery-03', 'v27lb-g1d-c720-public-01'),
            ('55.62', '58.33'),
            ('eligible as the second spare', 'eligible as a rolling leader'),
            ('qualification-rescue-v279/receipt.json', 'qualification-v279/receipt.json'),
            ("and not flags['date_table']", "and flags['date_table']"),
        ]:
            assert before in raw, before
            raw = raw.replace(before, after)
    if target == 'export-c720-v279.py':
        raw = replace(raw, 'import hashlib,json,shutil,subprocess,time,os', 'import argparse,hashlib,json,shutil,subprocess,time,os')
        before = "image=load(out/'image.json')['image_id'];assert load(out/'K1.json')['verdict']=='PASS'"
        after = """parser=argparse.ArgumentParser(description='Export only the checked c720 image')
parser.add_argument('--execute',action='store_true');args=parser.parse_args()
required=[out/'image.json',out/'K1.json',root/'outputs/handoff/v22/C/v27C-c720-final-output-contract-v279.json',root/'outputs/handoff/v22/C/v27C-c720-cpu3-independent-review.json']
missing=[str(p.relative_to(root)) for p in required if not p.exists()]
if missing:
 print(json.dumps({'status':'BLOCKED_C720_EXPORT_INPUTS','missing':missing,'mutated':False}));raise SystemExit(2 if args.execute else 0)
image=load(out/'image.json')['image_id'];assert load(out/'K1.json')['verdict']=='PASS'"""
        raw = replace(raw, before, after)
        raw = replace(raw, "tool=root/'research/lifemate/tools/check_portal_tar.py'", "if not args.execute:\n print(json.dumps({'status':'READY_C720_EXPORT','mutated':False}));raise SystemExit\nglobal_lock=root/'outputs/handoff/mac-model.lockdir'\nassert not global_lock.exists()\nassert not subprocess.check_output(['docker','ps','-q']).strip()\ntool=root/'research/lifemate/tools/check_portal_tar.py'")
        raw = replace(raw, "lock=out/'export-active.json'", "global_lock.mkdir()\n(global_lock/'owner.json').write_text(json.dumps({'pid':os.getpid(),'operation':'c720-export','time':datetime.now().astimezone().isoformat()})+'\\n')\nlock=out/'export-active.json'")
        raw = replace(raw, " lock.unlink(missing_ok=True)", " lock.unlink(missing_ok=True)\n (global_lock/'owner.json').unlink()\n global_lock.rmdir()")
    assert 'v27C-S2-' not in raw and 'v27C-S3-' not in raw and 'outputs/release/v26-s2-pre' not in raw
    assert 'outputs/release/v27-s3' not in raw
    compile(raw, target, 'exec')
    pending[target] = raw
    records.append({'source': original, 'source_sha256': sha(work / original),
        'target': target, 'target_sha256': hashlib.sha256(raw.encode()).hexdigest()})
for name, raw in pending.items():
    with (work / name).open('x') as handle:
        handle.write(raw)
receipt = work / 'c720-finishing-prepared-v279.json'
with receipt.open('x') as handle:
    json.dump({'time': datetime.now().astimezone().isoformat(), 'status': 'PREPARED_REQUIRE_SEPARATE_REVIEW',
        'scripts': records, 'image_approved': False, 'archive_approved': False}, handle, indent=2)
print(json.dumps({'status': 'PREPARED', 'scripts': len(records), 'executed': False}))
