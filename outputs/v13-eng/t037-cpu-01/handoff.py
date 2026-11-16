import datetime,hashlib,json,os,re,shutil
from pathlib import Path
OUT=Path('outputs/v13-eng/t037-cpu-01');BUS=Path('outputs/handoff/v13');now=datetime.datetime.now().astimezone().isoformat(timespec='seconds')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def atomic(p,s):
 q=p.with_name('.'+p.name+'.eng.tmp');q.write_text(s);os.replace(q,p)
log=(OUT/'unittest-01.log').read_text();assert 'OK (skipped=7)' in log;tests=int(re.search(r'Ran (\d+) tests',log)[1]);assert tests==1080
assert (OUT/'ruff-02.log').read_text().strip()=='All checks passed!'
assert all(x['passed'] for x in json.loads((OUT/'preflight-01.json').read_text())['layouts'])
assert all(x['passed'] for x in json.loads((OUT/'cpu2-01.json').read_text())['cases'])
archived=json.loads((OUT/'archived-runtime.json').read_text());assert len(archived['cases'])==2
assert all(x['corrected_acceptance']['valid'] and not x['old_refusal']['valid'] and x['report_unmodified'] for x in archived['cases'])
current=json.loads((OUT/'payload/manifest.json').read_text());parent=json.loads(Path('outputs/v13-eng/t036-cpu-03/payload/manifest.json').read_text())
changed=[n for n,h in current['files_sha256'].items() if parent['files_sha256'].get(n)!=h];assert changed==['config.json','v13_reviewed_image.py']
paths=[OUT/n for n in ['freeze.json','focused-01.log','unittest-01.log','ruff-01.log','ruff-02.log','preflight-01.json','cpu2-01.json','archived-runtime.json','archived-runtime.py']]+sorted((OUT/'source').rglob('*.py'))
for case in ['accepted','post_cuda_mutation']:paths+=sorted((OUT/('cpu2-'+case)).rglob('*.json'));paths+=list((OUT/('cpu2-'+case)).glob('*.jsonl'))
paths += [Path('outputs/v13-eng/t034-cpu-01/torch-01.log'),Path('outputs/v13-eng/t036-cpu-03/report.json'),Path('outputs/v13-arch/t037-source-01/receipt.json')]
paths += [Path(x['path']) for x in archived['cases']]
report=json.loads((OUT/'freeze.json').read_text());report.update(time=now,full_data_tests=tests,expected_skips=7,focused_tests=26,cpu2=True,preflight4=True,ruff=True,unchanged_cpu_torch_tests_reused=72,receipts={str(p):sha(p) for p in paths},launch_approved=False,dev_a_looks=0,parameter_audit='No model artifacts changed or loaded; BEST remains 5,321,691,648 parameters',cpu_environment={'python':'.venv-full/bin/python','PYTHONPATH':'src:scripts','LIFEMATE_DATA_ROOT':'../../../Downloads/train+public_test','ruff':'.venv/bin/ruff'},changed_parent_members=changed,unchanged_parent_members=14,archived_full_reports=2,archived_artificial_refusals=sum(len(x['refusals']) for x in archived['cases']),scope='Only reviewed MarkupSafe3.0.4 dictionary absence; exact official source and selected metadata/active origin/RECORD required. Raw null/not_declared preserved, no dynamic attribute call. Other root requirements, Torch literal image/source/RECORD exception, native selectors, final wrapper and original numerical function unchanged.',inherited_report_ticket_labels={'numerical':'T-034','wrapper':'T-036','outer_manifest_and_notebook':'T-037'},initial_command_correction='Initial Ruff path .venv-full/bin/ruff absent; no Ruff execution there. Existing .venv/bin/ruff check . passes; both logs preserved.',publication_pending=True)
with (OUT/'report.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
message=f'T037 CPU {report["manifest_sha256"][:8]}/{report["notebook_sha256"][:8]}: only config and reviewed-image acceptance changed;14 parent members unchanged, including original component2b681c0d, wrapper/native/final guards, observer,73versions/install AST. Both complete archived T035/T036 observations reproduce old refusal and corrected acceptance without altering raw null/not_declared or inactive metadata.34 artificial archived refusals,26focused,1080full-data7skips,CPU2 real missing-version shape,preflight4,Ruff pass;72 unchanged numerical CPU tests reused. Exact MarkupSafe3.0.4 official source/metadata/RECORD required; conflicting or malformed values and other root absences refuse. No public imports/tensors/model/targets/remote work; separate exact execution review required.'
lock=BUS/'.lockdir';lock.mkdir()
try:
 p=BUS/'tickets/T-037.json';t=json.loads(p.read_text());assert t['stage']=='running' and not t['launch_approved'];t['timestamps']['cpu_preparation']=now;t['implementation']={'cpu_preparation_complete':True,'cpu_report':str(OUT/'report.json'),'manifest_sha256':report['manifest_sha256'],'notebook_sha256':report['notebook_sha256'],'scope':'CPU only; separate exact launch review pending'};atomic(p,json.dumps(t,indent=2)+'\n')
 p=BUS/'INBOX-ARCH.md';atomic(p,p.read_text()+f'\n## [new] {now} — T037 exact CPU handoff\n{message}\nReport `{OUT}/report.json`. Inherited component/wrapper report ticket labels T034/T036 remain byte-identical; outer manifest/notebook identify T037. Initial unavailable Ruff executable corrected to existing .venv/bin/ruff; both logs retained.\n')
 p=BUS/'DECISIONS.md';atomic(p,p.read_text()+f'\n- {now} — T-037 ENG CPU preparation: {message} `{OUT}/report.json`.\n')
 atomic(BUS/'heartbeat-ENG.json',json.dumps({'time':now,'current_ticket':'T037 exact CPU package handed off','next_check':'ARCH independent execution review; publish tested correction','state':'active'},indent=2)+'\n')
finally:lock.rmdir()
p=Path('research/lifemate/ENG-FINDINGS.jsonl');n=max(int(json.loads(s)['id'].split('-')[1]) for s in p.read_text().splitlines())+1
with p.open('a') as f:f.write(json.dumps({'id':f'ENG13-{n:03d}','time':now,'claim':message,'evidence':[str(OUT/'report.json')],'status':'confirmed'})+'\n')
p=Path('research/lifemate/ENG-NOW.md');lines=p.read_text().splitlines();lines[1]=f'- Updated: {now}; branch codex/lifemate-autopilot; disk {shutil.disk_usage(".").free/2**30:.0f} GiB; T037 source ready to publish.';lines[3]='- Next: publish tested T037 correction; ARCH exact package review before any execution.';lines[5]=f'- Running: no GPU/Mac model. T037 CPU {report["manifest_sha256"][:8]}/{report["notebook_sha256"][:8]}:1080 full-data/7 skips,26 focused,34 archived refusals,CPU2/preflight4/Ruff pass.';atomic(p,'\n'.join(lines)+'\n');assert len(lines)<=30
print(json.dumps({'report':str(OUT/'report.json'),'tests':tests,'sha256':sha(OUT/'report.json')}))
