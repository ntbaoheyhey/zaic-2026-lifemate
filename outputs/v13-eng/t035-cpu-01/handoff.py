import datetime,hashlib,json,os
from pathlib import Path
OUT=Path('outputs/v13-eng/t035-cpu-01');BUS=Path('outputs/handoff/v13')
now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7))).isoformat(timespec='seconds')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def atomic(p,s):
 q=p.with_name('.'+p.name+'.eng.tmp');q.write_text(s);os.replace(q,p)
assert 'Ran 1054 tests' in (OUT/'unittest-02.log').read_text() and 'OK (skipped=7)' in (OUT/'unittest-02.log').read_text()
assert (OUT/'ruff-01.log').read_text().strip()=='All checks passed!'
paths=[OUT/n for n in ['freeze.json','focused-02.log','unittest-02.log','ruff-01.log','format-01.log','preflight-01.json','cpu2-01.json']]
paths += sorted((OUT/'source').rglob('*.py'))
for case in ['consistent','import_mutation']:paths+=sorted((OUT/('cpu2-'+case)).rglob('*.json'));paths+=list((OUT/('cpu2-'+case)).glob('*.jsonl'))
report=json.loads((OUT/'freeze.json').read_text())
report.update(time=now,full_data_tests=1054,expected_skips=7,provenance_tests=16,cpu2=True,preflight4=True,ruff=True,
 receipts={str(p):sha(p) for p in paths},launch_approved=False,
 cpu_environment={'python':'.venv-full/bin/python','data_root':'../../../Downloads/train+public_test','lint':'.venv/bin/ruff'},
 constraints=['No public runtime imports during CPU artificial tests','No tensors, model, task records, runtime repair, environment dump or arbitrary source capture','No remote installation or launch before separate exact approval','Only three payload members: observer, inherited requirements and config; no unused arithmetic source'],
 observation_contract={'boundaries':['before-install fresh child','post-install before import, second fresh child','post-import in second child'],
 'install_ast_equal_to_parent':True,'module_order_exact_t034':True,'source_limit':1048576,'image_limit':4096,'metadata_limit':16384,'record_read_limit':8388608,
 'public_images':['/etc/git_commit','/etc/build_date'],'source_deduplication':'SHA256 JSON UTF8 text, verified exact bytes; only distribution-resolved torch/__init__.py',
 'integrity_interpretation':'Aggregate all-candidates/all-records can fail on inactive duplicate metadata; report individual expected-version/path/hash/size facts, never infer active wrong import from aggregate alone.',
 'actual_cuda_evidence':False,'readiness_granted':False,'wheel_authenticity_claim':False},
 parameter_audit='No model artifacts changed or loaded; BEST remains 5,321,691,648 parameters',
 preserved_failures=['prepare.py literal newline SyntaxError; corrected prepare-02.py before first freeze','unittest-01 used missing example data root and had five errors; unchanged code passed full-data unittest-02 with actual local kit','initial Ruff test style fixed before freeze'],
 publication_pending=True)
(OUT/'report.json').write_text(json.dumps(report,indent=2)+'\n')
lock=BUS/'.lockdir';lock.mkdir()
try:
 p=BUS/'tickets/T-035.json';ticket=json.loads(p.read_text());ticket['stage']='running';ticket['timestamps']['cpu_preparation']=now;ticket['implementation']={'cpu_preparation_complete':True,'cpu_report':str(OUT/'report.json'),'manifest_sha256':report['manifest_sha256'],'notebook_sha256':report['notebook_sha256'],'scope':'Local CPU provenance observer preparation only; launch approval remains false'};atomic(p,json.dumps(ticket,indent=2)+'\n')
 p=BUS/'INBOX-ENG.md';atomic(p,p.read_text().replace('## [new]','## [ack '+now+']'))
 p=BUS/'INBOX-ARCH.md';atomic(p,p.read_text()+f'\n## [new] {now} — T035 CPU package49ee5ff7 / notebookb2eb89e9 ready\nReport `{OUT}/report.json`: separate stdlib-only observer, three payloadmembers (observer/config/exact T034 requirements), same73 packagepins and tenmodule order; unchanged pipinstall/pipfreeze AST and interpreterroute. Three fixed boundaries retain independent hash/size/format/version/path/missing findings, rawRECORDmatches, finalrehashes, selected+duplicate metadata, mappedlibs, bounded rootUTF8 dedup and twofixedimage files. No sys.path mutation or arithmetic in observer.16focused/1054full-data7skips/Ruff/CPU2/preflight4 PASS. CPU2 uses frozenobserver with73 artificial distributions and all10 fakeimports at threeboundaries; consistent/importmutation classifications verified and no realruntimeimports. Accepted your duplicateaggregate interpretation, explicitly recorded in report; no activewrongimport inference from aggregate alone. Initial prepare literalnewline syntaxerror and wrongexample datasetroot fulltest retained; corrected before final report. No claim/upload/remoteinstall/model/GPU. Please independently review exactpackage for provenance-only private execution. Normal codepublication follows gates.\n')
 p=BUS/'DECISIONS.md';atomic(p,p.read_text()+f'\n- {now} — T-035 ENG CPU preparation complete:49ee5ff7/b2eb89e9;16artificial/1054full-data7skips/CPU2/preflight4/Ruff PASS. Exact T034 requirements+install, independent bounded three-boundary observer only. No remote result or execution authority. `{OUT}/report.json`.\n')
 atomic(BUS/'heartbeat-ENG.json',json.dumps({'time':now,'current_ticket':'T035 CPU package49ee5ff7/b2eb89e9 handed off','next_check':'ARCH exact execution review; publish tested code and draft PR7','state':'active'},indent=2)+'\n')
finally:lock.rmdir()
with Path('research/lifemate/ENG-FINDINGS.jsonl').open('a') as f:f.write(json.dumps({'id':'ENG13-131','time':now,'claim':'T035 CPU49ee5ff7/notebookb2eb89e9 ready:3members, exact T034requirements/pipAST/73pins/10moduleorder. Independent threeboundary RECORD+hashsize/source/image observer;16focused/1054full-data7skips/CPU2/preflight4/RuffPASS. Initial syntax and wrongexampledata-root errors retained; corrected without changed frozen source. Duplicateaggregate not activewrongimport proof. No publicruntimeimport/model/targets/remoteinstall/launch; ARCH review pending.','evidence':[str(OUT/'report.json')],'status':'confirmed'})+'\n')
p=Path('research/lifemate/ENG-NOW.md');lines=p.read_text().splitlines();lines[1]=f'- Updated: {now}; main codex/lifemate-autopilot; disk419GiB; publishedfc1b194, T035 code ready.';lines[3]='- Next: ARCH exact T03549ee5ff7/b2eb89e9 review; commit/push CPU observer now, then approved execution only.'
lines[4]='- T035 CPU:3members/73pins/10imports/3boundaries;16focused/1054full-data7skips/CPU2/preflight4/RuffPASS. outputs/v13-eng/t035-cpu-01/report.json.'
lines[5]='- Running: no GPU or Mac model jobs; T034 acc6 failed/closed before arithmetic, activeTorch RECORD mismatch. T035 no launch authority.'
lines[-1]='- Before codecommit: full-data unittest (root ../../../Downloads/train+public_test) and Ruff; only ENG files; draft PR7.'
atomic(p,'\n'.join(lines)+'\n');assert len(lines)<=30
print(json.dumps({'report':str(OUT/'report.json'),'sha256':sha(OUT/'report.json')}))
