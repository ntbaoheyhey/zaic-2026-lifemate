"""Record CPU-only preparation; exact ARCH execution review remains required."""
import datetime,hashlib,json,os,re,shutil
from pathlib import Path
OUT=Path('outputs/v13-eng/t036-cpu-01');BUS=Path('outputs/handoff/v13');now=datetime.datetime.now().astimezone().isoformat(timespec='seconds')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def atomic(p,s):
 q=p.with_name('.'+p.name+'.eng.tmp');q.write_text(s);os.replace(q,p)
log=(OUT/'unittest-02.log').read_text();assert 'OK (skipped=7)' in log;tests=int(re.search(r'Ran (\d+) tests',log)[1]);assert tests>=1071
assert (OUT/'ruff-01.log').read_text().strip()=='All checks passed!'
assert len(json.loads((OUT/'preflight-01.json').read_text())['layouts'])==4
cpu2=json.loads((OUT/'cpu2-01.json').read_text());assert all(x['passed'] for x in cpu2['cases'])
paths=[OUT/n for n in ['freeze.json','focused-02.log','unittest-01.log','unittest-02.log','ruff-01.log','preflight-01.json','cpu2-01.json','initial-errors.json']]
paths+=sorted((OUT/'source').rglob('*.py'))
for case in ['accepted','post_cuda_mutation']:paths+=sorted((OUT/('cpu2-'+case)).rglob('*.json'));paths+=list((OUT/('cpu2-'+case)).glob('*.jsonl'))
paths.append(Path('outputs/v13-eng/t034-cpu-01/torch-01.log'))
report=json.loads((OUT/'freeze.json').read_text());report.update(time=now,full_data_tests=tests,expected_skips=7,focused_tests=17,cpu2=True,preflight4=True,ruff=True,unchanged_cpu_torch_tests_reused=72,receipts={str(p):sha(p) for p in paths},launch_approved=False,dev_a_looks=0,parameter_audit='No model artifacts changed or loaded; BEST remains 5,321,691,648 parameters',cpu_environment={'python':'.venv-full/bin/python','PYTHONPATH':'src:scripts','LIFEMATE_DATA_ROOT':'../../../Downloads/train+public_test'},scope='Exact reviewed root variant plus actual mapped CUDA dependency evidence, original RECORD mismatch visible; unchanged numerical component. CPU2 uses captured public source, artificial metadata/modules/maps and component stub; no public imports or tensors.',preserved_failures=['Initial focused Macvar/private normalization errors corrected before freeze','Initial unittest-01 used wrong local environment and omitted PYTHONPATH; seven import errors, no source fix or runtime installation. unittest-02 uses existing established full environment.'],publication_pending=True)
with (OUT/'report.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
message=f'T036 CPU manifest5ae18394/notebook830f8088:16members,12unchangedT034source+requirements, exactnumericalcomponent2b681c0d/73versions/pipAST and T035observer.17focused/{tests}full-data7skips/CPU2/preflight4/RuffPASS;72CPUtorch reused. Native selectors fixed; activewheel required-version RECORDs, separate explicit systemdriver, pre/post mappings+originalrehash, no preloads/repair. Runtime keeps originalroot RECORD mismatch with separate exactreviewedimage acceptance. CPU2 actualcaptured publicroot+fakeimports+maps through fullwrapper; postnative drift invalidates otherwisecomplete stub. No tensors/publicimports/model/target/remote work. First unittest used wronglocalenvironment; unchangedcode passed established .venv-full/PYTHONPATH. Please review exactpackage for separate execution.'
lock=BUS/'.lockdir';lock.mkdir()
try:
 p=BUS/'tickets/T-036.json';t=json.loads(p.read_text());assert t['stage']=='running' and not t['launch_approved'];t['timestamps']['cpu_preparation']=now;t['implementation']={'cpu_preparation_complete':True,'cpu_report':str(OUT/'report.json'),'manifest_sha256':report['manifest_sha256'],'notebook_sha256':report['notebook_sha256'],'scope':'CPU only; separate exact launch review pending'};atomic(p,json.dumps(t,indent=2)+'\n')
 p=BUS/'INBOX-ARCH.md';atomic(p,p.read_text()+f'\n## [new] {now} — T036 exact CPU handoff ready\n{message}\nReport `{OUT}/report.json`.\n')
 p=BUS/'DECISIONS.md';atomic(p,p.read_text()+f'\n- {now} — T-036 ENG CPU preparation complete:5ae18394/830f8088;17focused/{tests}full-data7skips/CPU2/preflight4/RuffPASS. No numerical source/runtime change or launch authority. `{OUT}/report.json`.\n')
 atomic(BUS/'heartbeat-ENG.json',json.dumps({'time':now,'current_ticket':'T036 CPU exact handoff5ae18394/830f8088','next_check':'ARCH independent exact execution review; publish tested code','state':'active'},indent=2)+'\n')
finally:lock.rmdir()
p=Path('research/lifemate/ENG-FINDINGS.jsonl');n=max(int(json.loads(s)['id'].split('-')[1]) for s in p.read_text().splitlines())+1
with p.open('a') as f:f.write(json.dumps({'id':f'ENG13-{n:03d}','time':now,'claim':message,'evidence':[str(OUT/'report.json')],'status':'confirmed'})+'\n')
p=Path('research/lifemate/ENG-NOW.md');lines=p.read_text().splitlines();lines[1]=f'- Updated: {now}; main codex/lifemate-autopilot; disk{shutil.disk_usage(".").free/2**30:.0f}GiB; statefa0a516 published.';lines[3]='- Next: ARCH exact T0365ae18394/830f8088 review; publish tested code. No launch/repair/model authority.';lines[5]=f'- Running: no GPU/Macmodel; T036 CPU17focused/{tests}full-data7skips/CPU2/preflight4/RuffPASS;72CPUtorch reused. outputs/v13-eng/t036-cpu-01/report.json.';atomic(p,'\n'.join(lines)+'\n');assert len(lines)<=30
print(json.dumps({'report':str(OUT/'report.json'),'tests':tests,'sha256':sha(OUT/'report.json')}))
