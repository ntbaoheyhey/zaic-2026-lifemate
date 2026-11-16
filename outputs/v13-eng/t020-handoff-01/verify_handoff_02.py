import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from export_v13_evidence import safe_text, sha

root=Path('.').resolve()
out=Path('outputs/v13-eng/t020-handoff-01')
files=[Path('README.md'),Path('docs/COLLABORATION.md'),Path('scripts/export_v13_evidence.py'),Path('tests/test_export_v13_evidence.py'),*Path('docs/team').rglob('*')]
files=sorted(p for p in files if p.is_file())
tracked=set(subprocess.check_output(['git','ls-files'],text=True).splitlines())
intended={str(p) for p in files}
links=[]
for p in files:
    if p.suffix not in ('.py',):
        safe_text(p.read_bytes())
    if p.suffix!='.md':
        continue
    for target in re.findall(r'\]\(([^)]+)\)',p.read_text()):
        target=target.split('#')[0]
        if not target or re.match(r'\w+://',target):
            continue
        q=(p.parent/target).resolve()
        assert q.is_relative_to(root)
        rel=str(q.relative_to(root))
        assert q.is_file() and rel in tracked|intended,(p,target)
        links.append({'file':str(p),'target':target,'integrated_path':rel})
snapshot=Path('docs/team/evidence/v13-20261106-01')
manifest=json.loads((snapshot/'manifest.json').read_text())
assert (snapshot/'COMPLETE').read_text().strip()==sha((snapshot/'manifest.json').read_bytes())
for p,h in manifest['files_sha256'].items():
    assert sha((snapshot/p).read_bytes())==h
assert sha((snapshot/'export-plan.json').read_bytes())==manifest['plan_sha256']
runtime=json.loads(Path('docs/team/baseline-runtime.json').read_text())
for p,h in runtime['source_receipt_sha256'].items():
    assert sha((out/'metadata'/p).read_bytes())==h
docplan=json.loads((out/'access-and-docs-plan.json').read_text())
for p,item in docplan['arch_docs'].items():
    assert sha(Path(p).read_bytes())==item['sha256']
    assert Path(p).read_bytes()==subprocess.check_output(['git','show',item['commit']+':'+p])
for receipt,expected in [('unittest-02.log','Ran 962 tests'),('unit-03.log','Ran 7 tests'),('ruff-02.log','All checks passed!'),('format-02.log','2 files already formatted')]:
    assert expected in (out/receipt).read_text()
assert 'OK (skipped=7)' in (out/'unittest-02.log').read_text()
receipts=['plan.json','access-and-docs-plan.json','evidence-export-plan.json','export-failure-01.json','export-failure-02.json','unit-03.log','unittest-02.log','ruff-02.log','format-02.log','prepare_manifest.py','verify_handoff.py','verify_handoff_02.py','report.json']
report={
 'ticket':'T-020','status':'measured; independent ARCH review pending',
 'files_sha256':{str(p):sha(p.read_bytes()) for p in files},
 'receipt_sha256':{str(out/p):sha((out/p).read_bytes()) for p in receipts},
 'input_metadata_pins':len(runtime['source_receipt_sha256']),
 'package_file_pins':len(runtime['sealed_package']['files_sha256']),
 'parameter_count':runtime['total_parameters'],
 'package_and_model_checks':'Frozen package, main/ASR merged weight pins, controller config, retrieval pins and original T4 runtime agree with the approved receipts; 68 Phase0 file receipts reused.',
 'source_entries':len((snapshot/'SOURCES.jsonl').read_text().splitlines()),
 'ticket_entries':len(json.loads((snapshot/'tickets.json').read_text())),
 'export_status':manifest['status'],'export_source_pins':len(manifest['source_sha256']),
 'relative_links':links,'all_relative_links_resolve_in_integrated_checkout':True,
 'arch_docs_exact_commit':'668b7d1',
 'privacy_review':'Text metadata only. No train rows, labels, audio, weights, prediction bodies, credentials or personal filesystem paths in exported files. Original source statements reviewed; marker scan is supplemental, not a universal secret detector.',
 'checks':{'focused':7,'full_tests':962,'skips':7,'ruff':'PASS','changed_python_format':'PASS'},
 'prior_failures':'Initial absolute-path matcher rejected relative outputs/kaggle; initial source-ID matcher omitted S02b/S05b. Both rejected before output creation; failure receipts and original plan preserved.',
 'limitations':['v13 NOT LOCKED; Phase3/4 remain open','T018 same-Mac CPU setup reused; no new installation','No model load, replay, training, upload or GPU job','Private access/fresh GPU installation/offline GPU container/A30 remain unverified','Snapshot becomes historical when live-bus metadata changes; receipt bodies remain private'],
}
if (out/'report-02.json').exists():
    raise ValueError('Preserve prior report')
(out/'report-02.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['input_metadata_pins','package_file_pins','source_entries','ticket_entries','checks']}))
