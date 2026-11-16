import datetime,hashlib,json,os,re,shutil
from pathlib import Path
OUT=Path('outputs/v13-eng/t036-cpu-03');BUS=Path('outputs/handoff/v13');now=datetime.datetime.now().astimezone().isoformat(timespec='seconds')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def atomic(p,s):
 q=p.with_name('.'+p.name+'.eng.tmp');q.write_text(s);os.replace(q,p)
log=(OUT/'unittest-01.log').read_text();assert 'OK (skipped=7)' in log;tests=int(re.search(r'Ran (\d+) tests',log)[1]);assert tests==1074
assert (OUT/'ruff-01.log').read_text().strip()=='All checks passed!'
assert len(json.loads((OUT/'preflight-01.json').read_text())['layouts'])==4
assert all(x['passed'] for x in json.loads((OUT/'cpu2-01.json').read_text())['cases'])
paths=[OUT/n for n in ['freeze.json','focused-01.log','unittest-01.log','ruff-01.log','preflight-01.json','cpu2-01.json']]+sorted((OUT/'source').rglob('*.py'))
for case in ['accepted','post_cuda_mutation']:paths+=sorted((OUT/('cpu2-'+case)).rglob('*.json'));paths+=list((OUT/('cpu2-'+case)).glob('*.jsonl'))
paths += [Path('outputs/v13-eng/t034-cpu-01/torch-01.log'),Path('outputs/v13-eng/t036-cpu-01/report.json')]
report=json.loads((OUT/'freeze.json').read_text());report.update(time=now,full_data_tests=tests,expected_skips=7,focused_tests=20,cpu2=True,preflight4=True,ruff=True,unchanged_cpu_torch_tests_reused=72,receipts={str(p):sha(p) for p in paths},launch_approved=False,dev_a_looks=0,parameter_audit='No model artifacts changed or loaded; BEST remains 5,321,691,648 parameters',cpu_environment={'python':'.venv-full/bin/python','PYTHONPATH':'src:scripts','LIFEMATE_DATA_ROOT':'../../../Downloads/train+public_test'},scope='Exact reviewed image/source/original raw RECORD row; mismatch remains visible; fixed mapped CUDA/NVIDIA contract and required pre/post evidence. Unchanged T034 numerical component.',difference_from_previous='ARCH final-boundary finding closed with guarded_component finally: durable final source guard after successful or failed component, preserves both errors and post-CUDA capture. Numerical function unchanged; snapshots01/02 retained.',publication_pending=True)
with (OUT/'report.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
message='T036 corrected CPU f9d25898/notebookbeefa999: final source/module/RECORD/image guard always executes after component success or exception, retains both errors and source-after.json; postCUDA still runs. Literal RECORD row retained.16members/12unchangedT034sources+requirements/73versions/installAST, originalcomponent2b681c0d unchanged.20focused/1074full-data7skips/CPU2/preflight4/RuffPASS;72CPUtorch reused. Priorfreezes5ae18394/f34f8ae7 preserved; ARCH independent45pins/24rootrefusals already accepted02. No publicimports/tensors/model/target/remoteinstall/launch; separate exact ARCH review pending.'
lock=BUS/'.lockdir';lock.mkdir()
try:
 p=BUS/'tickets/T-036.json';t=json.loads(p.read_text());assert not t['launch_approved'];t['timestamps']['cpu_corrected']=now;t['implementation']['previous_cpu_report']=t['implementation']['cpu_report'];t['implementation'].update(cpu_report=str(OUT/'report.json'),manifest_sha256=report['manifest_sha256'],notebook_sha256=report['notebook_sha256']);atomic(p,json.dumps(t,indent=2)+'\n')
 p=BUS/'INBOX-ARCH.md';atomic(p,p.read_text()+f'\n## [new] {now} — T036 corrected exact CPU handoff\n{message}\nReport `{OUT}/report.json`.\n')
 p=BUS/'DECISIONS.md';atomic(p,p.read_text()+f'\n- {now} — T-036 ENG corrected CPU: {message} `{OUT}/report.json`.\n')
 atomic(BUS/'heartbeat-ENG.json',json.dumps({'time':now,'current_ticket':'T036 corrected CPUf9d25898/beefa999 handed off','next_check':'ARCH exact execution review; publish correction','state':'active'},indent=2)+'\n')
finally:lock.rmdir()
p=Path('research/lifemate/ENG-FINDINGS.jsonl');n=max(int(json.loads(s)['id'].split('-')[1]) for s in p.read_text().splitlines())+1
with p.open('a') as f:f.write(json.dumps({'id':f'ENG13-{n:03d}','time':now,'claim':message,'evidence':[str(OUT/'report.json')],'status':'confirmed'})+'\n')
p=Path('research/lifemate/ENG-NOW.md');lines=p.read_text().splitlines();lines[1]=f'- Updated: {now}; main codex/lifemate-autopilot; disk{shutil.disk_usage(".").free/2**30:.0f}GiB; source8e82a67 published.';lines[3]='- Next: ARCH exact T036f9d25898/beefa999 review; publish finalboundary correction. No launch/repair/model authority.';lines[5]='- Running: no GPU/Macmodel; T036 CPU20focused/1074full-data7skips/CPU2/preflight4/RuffPASS;72CPUtorch reused. outputs/v13-eng/t036-cpu-03/report.json.';atomic(p,'\n'.join(lines)+'\n');assert len(lines)<=30
print(json.dumps({'report':str(OUT/'report.json'),'tests':tests,'sha256':sha(OUT/'report.json')}))
