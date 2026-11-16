"""Derive the remaining S3 operations from the proven S1b/VK2 procedures."""
import hashlib
import json
import py_compile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
work = root / 'work/v27'
created = {}

def derive(old, new, replacements):
    source = work / old
    text = source.read_text()
    for before, after, count in replacements:
        assert text.count(before) == count, (old, before, text.count(before), count)
        text = text.replace(before, after)
    dest = work / new
    assert not dest.exists(), 'Preserve existing operation: ' + new
    dest.write_text(text)
    py_compile.compile(str(dest), doraise=True)
    created[new] = {'source':old,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                    'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}

for name in ('seal-s3', 'build-s3-final'):
    derive(name+'-v278.py', name+'-v279.py', [
        ('2026-11-16T20:30:00+07:00','2026-11-16T18:00:00+07:00',1),
    ])

derive('s1b-cpu3.py','s3-cpu3-v279.py',[
    ('outputs/release/v27-s1b','outputs/release/v27-s3/final-build-v278',1),
    ('image-receipt.json','image.json',1),
    ("root/'context/release.json'", "root.parent/'context-v278/release.json'",2),
    ('lifemate-v27-s1b-cpu3','lifemate-v27-s3-cpu3',1),
    ("    assert container['HostConfig']['NetworkMode'] == 'none'",
     "    atomic_json(root/'cpu3-container-inspect.json', container)\n    assert container['Image'] == image_id\n    assert container['HostConfig']['NetworkMode'] == 'none'\n    assert any(m['Destination'] == '/data' and not m['RW'] for m in container['Mounts'])",1),
    ("            assert time.monotonic()-started < 23000, 'Bounded CPU smoke exceeded its overall deadline'",
     "            assert time.monotonic()-started < 23000, 'Bounded CPU smoke exceeded its overall deadline'\n            assert datetime.datetime.now().astimezone() < datetime.datetime.fromisoformat('2026-11-16T18:00:00+07:00'), 'Hard freeze reached'",1),
])
derive('s1b-vm.py','s3-vm-v279.py',[
    ('outputs/release/v27-s1b','outputs/release/v27-s3/final-build-v278',1),
    ('image-receipt.json','image.json',2),
    ('S1b real CPU3 smoke only','S3 real CPU3 smoke only',1),
    ('.lifemate-v27-s1b-cpu3-tmp','.lifemate-v27-s3-cpu3-tmp',1),
    ('        probe = "print(next(int(s.split()[1])/1024 for s in open(\'/proc/meminfo\') if s.startswith(\'SwapTotal:\')))"\n        observed_swap = float(subprocess.check_output(\n            [\'docker\', \'run\', \'--rm\', \'--network\', \'none\', \'--platform\', \'linux/amd64\',\n             image_id, \'python\', \'-c\', probe], text=True).splitlines()[-1])',
     "        meminfo = subprocess.check_output(\n            ['docker', 'run', '--rm', '--network', 'none', '--platform', 'linux/amd64',\n             image_id, 'cat', '/proc/meminfo'], text=True)\n        observed_swap = next(int(line.split()[1])/1024 for line in meminfo.splitlines() if line.startswith('SwapTotal:'))",1),
])
derive('s1b-smoke-driver.py','s3-smoke-driver-v279.py',[
    ('outputs/release/v27-s1b','outputs/release/v27-s3/final-build-v278',1),
    ('work/v27/s1b-vm.py','work/v27/s3-vm-v279.py',2),
    ('work/v27/s1b-cpu3.py','work/v27/s3-cpu3-v279.py',1),
    ("assert json.loads((out/'K1.json').read_text())['verdict']=='PASS'",
     "assert json.loads((out/'K1.json').read_text())['verdict']=='PASS'\nassert json.loads((root/'outputs/handoff/v22/C/v27C-S3-final-output-contract-v278.json').read_text())['verdict']=='GO'",1),
])
derive('export-s1b.py','export-s3-v279.py',[
    ('outputs/release/v27-s1b','outputs/release/v27-s3/final-build-v278',1),
    ('image-receipt.json','image.json',1),
    ('zac2026_lifemate_v27_s1b.tar.gz','zac2026_lifemate_v27_s3.tar.gz',1),
    ("tool=root/'research/lifemate/tools/check_portal_tar.py'",
     "assert datetime.now().astimezone().isoformat() < '2026-11-16T18:00:00+07:00'\nchecked=load(root/'outputs/handoff/v22/C/v27C-S3-final-output-contract-v278.json')\nassert checked['verdict']=='GO' and checked['image_id']==image\nassert load(out.parent/'context-v278/release.json')['status']=='sealed'\nassert shutil.disk_usage(root).free/2**30>=95\ntool=root/'research/lifemate/tools/check_portal_tar.py'",1),
])
receipt = {'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
           'status':'PREPARED_SYNTAX_CHECKED_NOT_EXECUTED','operations':created,
           'inference_source_changed':False,'image_approved':False,'archive_approved':False,
           'required_before_execution':'Raw full parity producer/checker GO; final sealed-context GO, then build/K5/CPU3/export in order.'}
(work/'finishing-v279-A.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt))
