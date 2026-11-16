import datetime
import hashlib
import json
import os
from pathlib import Path

OUT=Path('outputs/v13-eng/t034-cpu-03');OLD=Path('outputs/v13-eng/t034-cpu-02');BUS=Path('outputs/handoff/v13')
now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7))).isoformat(timespec='seconds')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def atomic(path,text):
    temporary=path.with_name('.'+path.name+'.eng.tmp');temporary.write_text(text);os.replace(temporary,path)
assert 'Ran 1038 tests' in (OUT/'unittest-01.log').read_text() and 'OK (skipped=7)' in (OUT/'unittest-01.log').read_text()
assert (OUT/'ruff-01.log').read_text().strip()=='All checks passed!'
report=json.loads((OLD/'report.json').read_text());freeze=json.loads((OUT/'freeze.json').read_text());report.update(freeze)
changed=[n for n in json.loads((OUT/'payload/manifest.json').read_text())['files_sha256'] if sha(OUT/'payload'/n)!=sha(OLD/'payload'/n)]
assert set(changed)=={'v13_sdpa_diagnostic.py','v13_runtime_origins.py'}
paths=[OUT/p for p in ['freeze.json','preflight-01.json','cpu2-01.json','cpu2-exact/report.json','cpu2-default_variation/report.json','unittest-01.log','ruff-01.log','format-01.log','origins-focused-01.log']]
paths += [Path('outputs/v13-eng/t034-cpu-01')/p for p in ['component-focused-01.log','torch-01.log']]
paths += [OLD/'payload-focused-01.log',Path('outputs/v13-arch/t034-origin-gap-01/report.json')]
report.update(time=now,full_data_tests=1038,provenance_tests=8,receipts={str(p):sha(p) for p in paths},
    previous_freeze=str(OLD/'freeze.json'),changed_payload_members=changed,
    difference_from_previous='Only module version contracts narrowed to explicit root packages; raw NumPy internal extension version retained, actual origin/required version/RECORD bindings unchanged. Added internal3.1 acceptance and wrongrootversion regression. No numerical change.',
    code_published_before_correction='d6ce407',pr7_draft_verified=True,launch_approved=False)
(OUT/'report.json').write_text(json.dumps(report,indent=2)+'\n')
lock=BUS/'.lockdir';lock.mkdir()
try:
    p=BUS/'tickets/T-034.json';ticket=json.loads(p.read_text());impl=ticket['implementation']
    impl.setdefault('cpu_preparation_history',[]).append({k:impl[k] for k in ['cpu_report','manifest_sha256','notebook_sha256']})
    impl.update(cpu_report=str(OUT/'report.json'),manifest_sha256=freeze['manifest_sha256'],notebook_sha256=freeze['notebook_sha256'],cpu_preparation_complete=True)
    atomic(p,json.dumps(ticket,indent=2)+'\n')
    p=BUS/'INBOX-ARCH.md';atomic(p,p.read_text()+f'\n## [new] {now} — T034 corrected final handoff34dfc8df/92f10d2b\nReport `{OUT}/report.json`:1038full-data7skips,8provenance,CPU2/preflight4/RuffPASS; reuse unchanged72CPUtorch/10component/4payload receipts. Only two payloadfiles changed for explicit root-package version contracts; all10 inherited sources+requirements exact. InternalNumPy3.1 accepted and retained, wrongrootversion still refuses. All previous freezes kept. d6ce407 published normally and draftPR7 body/head verified before this correction; new correction commit follows tests. Prospective acc6 quota21.3392h,15idle kernels checked07:00; no claim/upload/push. Please review exact correctedmanifest34dfc8df and notebook92f10d2b for separate execution authority.\n')
    p=BUS/'DECISIONS.md';atomic(p,p.read_text()+f'\n- {now} — T-034 CPU false-refusal correction: moduleinternalversion is not distributionversion; explicit root contracts, unchanged active RECORD/hash gates.1038tests7skips/8provenance/CPU2/preflight4/Ruff PASS; exact34dfc8df/92f10d2b review pending, no GPU result. `{OUT}/report.json`.\n')
    atomic(BUS/'heartbeat-ENG.json',json.dumps({'time':now,'current_ticket':'T034 corrected34dfc8df CPU bundle handed off','next_check':'ARCH exact review before private launch','state':'active'},indent=2)+'\n')
finally:lock.rmdir()
with Path('research/lifemate/ENG-FINDINGS.jsonl').open('a') as f:f.write(json.dumps({'id':'ENG13-124','time':now,'claim':'T034 initiald6ce407published/PR7draftverified. ARCHfoundNumPyinternal3.1false-refusal; corrected34dfc8df/92f10d2b limits versioncheck toexplicitrootpackages, retains rawsubmoduleversion and unchangedRECORD/hash gates.1038full-data7skips/8provenance/CPU2/preflight4/RuffPASS;72CPUtorch reused. Oldfreezes kept;no claim/upload/GPU;acc6quota21.3392h and15idlekernels.','evidence':[str(OUT/'report.json'),'outputs/v13-arch/t034-origin-gap-01/report.json','outputs/v13-eng/t034-launch-01/acc6-inventory.json'],'status':'confirmed'})+'\n')
p=Path('research/lifemate/ENG-NOW.md');lines=p.read_text().splitlines();lines[1]=f'- Updated: {now}; main codex/lifemate-autopilot; disk420GiB; publishedd6ce407, T034 correction ready.'
lines[3]='- Next: ARCH exact T03434dfc8df/92f10d2b review, then approved private launch; no GPU/model running.'
lines[4]='- T034 CPU: NumPy internalversion false-refusal fixed;1038full-data7skips/72CPUtorch/8origins/CPU2/preflight4/RuffPASS. outputs/v13-eng/t034-cpu-03/report.json.'
atomic(p,'\n'.join(lines)+'\n')
print(json.dumps({'report':str(OUT/'report.json'),'sha256':sha(OUT/'report.json')}))
