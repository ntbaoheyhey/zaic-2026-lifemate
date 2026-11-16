"""Independently check the pending S3 operations and missing-parity fail-closed gate."""
import ast
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
work = root/'work/v27'
out = root/'outputs/release/v27-s3'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
load = lambda p: json.loads(Path(p).read_text())
target = root/'outputs/handoff/v22/C/v27C-S3-operations-v279-model-freeze.json'
assert not target.exists()
checks = {}
for stem in ('seal-s3', 'build-s3-final'):
    prior = (work/(stem+'-v278.py')).read_text()
    current = (work/(stem+'-v279m.py')).read_text()
    assert current == prior.replace('2026-11-16T20:30:00+07:00', '2026-11-16T22:00:00+07:00')
    ast.parse(current)
    checks[stem] = {'only_changed':'build cutoff guard 22:00 VN','sha256':sha(work/(stem+'-v279m.py'))}
for name in ('s3-cpu3-v279m.py','s3-vm-v279.py','s3-smoke-driver-v279m.py','export-s3-v279m.py'):
    text = (work/name).read_text()
    ast.parse(text)
    assert 'outputs/release/v27-s3/final-build-v278' in text
    assert 'outputs/release/v27-s1b' not in text
    checks[name] = {'sha256':sha(work/name),'scope':'Syntax/path and preserved operational gate review; success path not executed.'}
cpu = (work/'s3-cpu3-v279m.py').read_text()
for token in ("lock.mkdir()", "shutil.disk_usage(root).free/2**30 >= 80", "'--network', 'none'", "dst=/data,readonly", "'bash', '/code/predict.sh'", "validate_rows(content, ids[:3], schema, catalog)", "cpu3-container-inspect.json", "root.parent/'context-v278/release.json'"):
    assert token in cpu, token
driver = (work/'s3-smoke-driver-v279m.py').read_text()
assert 'finally:' in driver and "'restore'" in driver and 'v27C-S3-final-output-contract-v278.json' in driver
vm = (work/'s3-vm-v279.py').read_text()
for token in ("'MemoryMiB': 32768", "'SwapMiB': 8192", "'docker', 'ps', '-q'", "'restored_at'", "'cat', '/proc/meminfo'"):
    assert token in vm
export = (work/'export-s3-v279m.py').read_text()
for token in ('>=95','>=80',"'2026-11-16T22:00:00+07:00'","checked['image_id']==image",'portal-static-precheck.json','portal-static-check.json',"['gzip','-t'", "partial.open('xb')"):
    assert token in export, token
context = out/'context-v278/release.json'
before = sha(context)
assert load(context)['status'] == 'qualification'
assert not (out/'seal-v278').exists() and not (out/'final-build-v278').exists()
assert not (out/'parity-evidence-v278/summary.json').exists()
result = subprocess.run([sys.executable,str(work/'seal-s3-v279.py'),'--execute'],cwd=root,capture_output=True,text=True,check=False)
assert result.returncode == 2, (result.returncode,result.stdout,result.stderr)
negative = json.loads(result.stdout)
assert negative['status'] == 'BLOCKED_RAW_PARITY' and negative['mutated'] is False
assert sha(context) == before and not (out/'seal-v278').exists() and not (out/'final-build-v278').exists()
record = {'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
          'verdict':'GO','scope':'Operational preparation only; missing-parity mutation guard independently exercised. No seal, image or archive approval.',
          'checks':checks,'negative_test':negative,'context_unchanged_sha256':before,
          'inference_source_changed':False,'success_paths_executed':False,'model_loaded':False,
          'seal_approved':False,'image_approved':False,'archive_approved':False,'separate_checker':True}
with target.open('x') as stream:
    json.dump(record,stream,indent=2)
    stream.write('\n')
print(json.dumps(record))
