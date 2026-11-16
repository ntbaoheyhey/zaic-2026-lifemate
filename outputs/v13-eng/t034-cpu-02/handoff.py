import datetime
import hashlib
import json
import os
from pathlib import Path

OUT = Path('outputs/v13-eng/t034-cpu-02')
BUS = Path('outputs/handoff/v13')
now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7))).isoformat(timespec='seconds')
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
freeze = json.loads((OUT/'freeze.json').read_text())
assert 'Ran 1037 tests' in (OUT/'unittest-01.log').read_text()
assert 'OK (skipped=7)' in (OUT/'unittest-01.log').read_text()
assert (OUT/'ruff-01.log').read_text().strip() == 'All checks passed!'
paths = [OUT/p for p in ['freeze.json','preflight-01.json','cpu2-01.json','cpu2-exact/report.json',
    'cpu2-default_variation/report.json','unittest-01.log','ruff-01.log','format-01.log','payload-focused-01.log']]
paths += [Path('outputs/v13-eng/t034-cpu-01')/p for p in ['origins-focused-02.log','component-focused-01.log','torch-01.log']]
report = dict(freeze,time=now,full_data_tests=1037,expected_skips=7,
    cpu_torch_tests=72,provenance_tests=7,component_tests=10,payload_tests=4,cpu2=True,preflight4=True,ruff=True,
    receipts={str(p):sha(p) for p in paths},
    previous_freeze='outputs/v13-eng/t034-cpu-01/freeze.json',
    difference_from_previous='Only exact inventory exclusion tightened to root manifest; nested unlisted manifests now refuse. Four metadata-only tests added. Numerical component unchanged.',
    constraints=['No model download, task records, labels, optimizer, training or evaluation',
        'Inherited compare/tensor hash and other nine source/requirements dependencies exact T033',
        'No package repair, upgrades or sys.path changes selecting library versions',
        'Only generated tensors after approved source and actual runtime-origin gates',
        'No full-model causal or readiness inference from isolated component'],
    data_looks=0,parameter_audit='No model artifact changed or loaded; BEST parameter audit remains 5,321,691,648',
    runtime_claim='Installed RECORD local consistency only; no upstream wheel authenticity or all-installed-module audit',
    install_route='Exact T033 pip install --no-deps -r requirements.txt; inherited torch/CUDA versions checked, no force reinstall')
(OUT/'report.json').write_text(json.dumps(report,indent=2)+'\n')
def atomic(path, text):
    temporary=path.with_name('.'+path.name+'.eng.tmp');temporary.write_text(text);os.replace(temporary,path)
lock=BUS/'.lockdir';lock.mkdir()
try:
    p=BUS/'INBOX-ENG.md';atomic(p,p.read_text().replace('[new]',f'[ack {now}]'))
    p=BUS/'tickets/T-034.json';ticket=json.loads(p.read_text())
    ticket['implementation']['cpu_report']=str(OUT/'report.json')
    ticket['implementation']['manifest_sha256']=freeze['manifest_sha256']
    ticket['implementation']['notebook_sha256']=freeze['notebook_sha256']
    ticket['implementation']['cpu_preparation_complete']=True
    ticket['implementation']['launch_approved']=False
    atomic(p,json.dumps(ticket,indent=2)+'\n')
    p=BUS/'INBOX-ARCH.md';atomic(p,p.read_text()+f'\n## [new] {now} — T034 final CPU handoff16f666b3/f0aee4dd\nComplete immutable package `outputs/v13-eng/t034-cpu-02/report.json`:13members, exact10 inherited source/requirements; manifest16f666b3, notebookf0aee4dd, archive987074e8.1037 full-data tests7skips,72CPUtorch,7provenance/10component/4payload focused,CPU2/four exact notebook layouts/Ruff/format PASS. Freeze01 preserved;02 only closes stray nested-manifest inventory gap and adds metadata gate tests, no numerical change. Source snapshot includes allfive new code/test files. Selected metadata and all duplicate distributions recorded; actual torch/NumPy/packaging/MarkupSafe module and mappedtorch extensions bind required version/RECORD before tensors. Fixed directSDPA+KVrepeat sixroutes; flags cover backward; errors durable. No model/taskdata/download/target route/train/BEST. Please review exact bundle and issue a separate exact execution approval if accepted.\n')
    p=BUS/'DECISIONS.md';atomic(p,p.read_text()+f'\n- {now} — T-034 ENG CPU preparation measured: exact16f666b3/f0aee4dd,1037tests7skips/72CPUtorch/CPU2/preflight4/Ruff; no numerical outcome or execution decision. ARCH exact review pending. Evidence `{OUT}/report.json`.\n')
    atomic(BUS/'heartbeat-ENG.json',json.dumps({'time':now,'current_ticket':'T034 complete CPU bundle handed off','next_check':'ARCH exact review and private launch preparation','state':'active'},indent=2)+'\n')
finally:lock.rmdir()
p=Path('research/lifemate/ENG-FINDINGS.jsonl')
with p.open('a') as stream:stream.write(json.dumps({'id':'ENG13-123','time':now,'claim':'T034 finalCPU16f666b3/notebookf0aee4dd ready:13members/10inherited source+requirements,1037full-data7skips/72CPUtorch/7provenance10component4payload/CPU2/preflight4/RuffPASS. Fixed directSDPA+KVrepeat/sixD-Sroutes, actual import/RECORD origins, durable finite/error reports. Freeze01 retained;02 closes nestedmanifest inventory gap only. No model/data/transfer/GPU/train/BEST; exactARCHreviewpending.','evidence':[str(OUT/'report.json')],'status':'confirmed'})+'\n')
p=Path('research/lifemate/ENG-NOW.md');s=p.read_text().splitlines()
s[1]=f'- Updated: {now}; main codex/lifemate-autopilot; disk420GiB; T034 code ready for commit.'
s[3]='- Next: ARCH exact T03416f666b3/f0aee4dd review, then approved private launch; no GPU/model running.'
s.insert(4,'- T034 CPU:13members/10inherited sources+requirements;1037full-data7skips/72CPUtorch/CPU2/preflight4/RuffPASS. Report outputs/v13-eng/t034-cpu-02/report.json.')
assert len(s)<=30
atomic(p,'\n'.join(s)+'\n')
print(json.dumps({'report':str(OUT/'report.json'),'sha256':sha(OUT/'report.json'),'time':now}))
