import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now, update_state
from launch_job import active, process_identity
from reserve_g1_pair import command_fingerprint
from lifemate import cli

V=Path('.codex-orchestrator/verification/T008-launch-01')
load=lambda p: json.loads(Path(p).read_text())
sha=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
before=load(V/'before.json')
plan=load('research/lifemate/g1-confirmation-plan-01.json')
s=load('outputs/autopilot-state.json')
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
remote=(V/'launch-remote.log').read_text().split()[0]
assert head==remote
assert not subprocess.check_output(['git','status','--porcelain'],text=True).strip()
assert subprocess.check_output(['git','branch','--show-current'],text=True).strip()=='codex/lifemate-autopilot'
assert len(s['running_jobs'])==1
j=s['running_jobs'][0]
assert j['id']==plan['members']['control']['id'] and active(j)
assert process_identity(j['pid'])==j['identity'] and process_identity(j['worker_pid'])==j['worker_identity']
assert s['dev_b_uses']==2 and s['validation_uses']==0
pair=s['g1_pairs'][plan['pair_id']]
assert pair['charged_uses']==1 and len(pair['members'])==2
records=[json.loads(line) for line in Path('research/lifemate/experiments.jsonl').read_text().splitlines()]
for key in [plan['pair_id']]+[m['id'] for m in plan['members'].values()]:
    matches=[e for e in records if e['id']==key+'-reservation']
    assert len(matches)==1 and matches[0]['at'] < j['started']
assert sum(e['id']==j['id']+'-launch-01' for e in records)==1
assert not any(e['id'] in [m['id'] for m in plan['members'].values()] for e in records)
assert hashlib.sha256(Path('research/lifemate/experiments.jsonl').read_bytes()[:before['journal_bytes']]).hexdigest()==before['journal_sha256']
for path, expected in before['protected_hashes'].items():
    assert sha(path)==expected
for role,m in plan['members'].items():
    assert command_fingerprint(m['command'])==pair['members'][role]['fingerprint']
assert not Path('outputs/g1-c1-dev-b-gold-01.run.json').exists()
assert not s['best']['g1_passed'] and 'G1' not in s['gate_passed']
run=load('outputs/g1-control-dev-b-gold-01.run.json')
assert run['samples']==80 and run['selection_sha256']==plan['data_sha256']['ordered_selection']
assert run['source_sha256']=={Path(p).name:h for p,h in plan['source_sha256'].items()}
assert run['working_tree_dirty'] is False
assert run['config']['controller']=='baseline' and '--resume' in j['cmd']
counts={}
for suffix in ['jsonl','traces.jsonl']:
    counts[suffix]=sum(1 for line in Path('outputs/g1-control-dev-b-gold-01.'+suffix).open('rb') if line.endswith(b'\n'))
assert max(counts.values())<80
gate=load('research/lifemate/g1-preflight-gate-01.json')
assert gate['passed'] and len(gate['checks'])==5 and all(gate['checks'].values())
assert 'Ran 225 tests' in (V/'unittest.log').read_text() and '\nOK\n' in (V/'unittest.log').read_text()
assert 'All checks passed!' in (V/'ruff-check.log').read_text()
assert '106 files already formatted' in (V/'ruff-format.log').read_text()
with patch.object(sys,'argv',['lifemate','infer','--root','/synthetic-unused','--model','models/qwen3.5-4b-4bit','--output','unused-default-check.jsonl']), patch.object(cli,'select_rows',return_value=[]), patch.object(cli,'tools_from_catalog',return_value={}), patch.object(cli,'declared_budget',return_value={}), patch.object(cli,'run_inference') as infer:
    cli.main()
    defaults=infer.call_args.args[0]
    assert defaults.controller=='baseline'
    assert not any(getattr(defaults,key) for key in ['ask_continues','recheck_empty_done','compact_tool_spec','normalize_arguments','ask_policy_fix'])
assert not Path('unused-default-check.jsonl').exists()
assert len(Path('research/lifemate/HANDOFF.md').read_text().splitlines())<=150
ignored=subprocess.run(['git','check-ignore','outputs/g1-control-dev-b-gold-01.jsonl','outputs/g1-control-dev-b-gold-01.traces.jsonl','models/qwen3.5-4b-4bit/model.safetensors'],capture_output=True,text=True)
(V/'gitignored-artifacts.log').write_text(ignored.stdout)
assert ignored.returncode==0 and len(ignored.stdout.splitlines())==3
stamp=now()
acceptance={'task':'T008','at':stamp,'status':'WAITING','model_job_active':True,'job':j,'counts':counts,'recheck_after_s':1200,'commit':head,'remote_head':remote,'reservation_commit':run['commit'],'tests':{'unittest':225,'skips':0,'ruff':'PASS','format':'PASS','default_cli_mock_parse':'baseline, flags OFF; no dataset/model/environment loaded'},'criteria':[
{'criterion':'Reservation + both runs journaled, dev-B counter exactly 2','status':'PARTIAL','evidence':'reserve_g1_pair.py exit0; pair+both member reservation events journaled before launch; dev_b_uses=2; control active and candidate unstarted; final run aggregates pending'},
{'criterion':'G1 decision with all v3 section7.3 checks in research/lifemate','status':'PENDING','evidence':'g1-preflight-gate-01.json has all5 dev-A checks PASS. Both80 dev-B runs and final G1 decision are pending; no gate falsely marked passed'},
{'criterion':'If passed: default switched with tests; full suite + Ruff green','status':'PENDING_G1','evidence':'CLI default baseline confirmed by mocked real parser; full225 tests/no skips and Ruff green. Switch deferred until G1 decision'},
{'criterion':'Commit pushed','status':'PASS','evidence':head+' matches origin/codex/lifemate-autopilot; clean worktree; reservation and launch commits pushed'}],
'invariants':{'source_and_pair_fingerprints_unchanged':True,'split_queue_prompt_unchanged':True,'historical_journal_prefix_preserved':True,'validation_uses':0,'candidate_unstarted':True,'run_provenance_matches':True,'live_job_identity_matches':True,'raw_artifacts_ignored':True,'dev_b_uses':2},'followups':[]}
atomic_write(V/'acceptance.json',acceptance)
update_state('outputs/autopilot-state.json',lambda old:{**old,'t008_verification':{'at':stamp,'status':'WAITING','acceptance':str(V/'acceptance.json'),'reservation_commit':run['commit'],'commit':head,'remote_head':remote,'tests':225,'ruff':'PASS','counts_at_verification':counts,'recheck_after_s':1200}})
handoff=f'''# T008 — WAITING
- G1 pair reserved via scripts/reserve_g1_pair.py: historical1 + pair1 = dev-B2/6; validation0/2.
- Frozen best C1=native, all experiment flags OFF; same80 dev-B gold IDs and model/config as baseline.
- Pair ID G1-baseline-C1-dev-B-gold-01; control G1-control-dev-B-gold-01; candidate G1-C1-dev-B-gold-01.
- Reservation+both member reservation events journaled BEFORE launch; full aggregate results still pending.
- Commits {run['commit']} (reservation) and {head} (launch), both pushed; remote verified.
- Control RUNNING: supervisor{j['pid']}, worker{j['worker_pid']}, started{j['started']}; exact PID/command/start verified.
- Worker log outputs/logs/g1-control-dev-b-gold-01-worker.log; supervisor same prefix-supervisor.log; tail -n5 only.
- Current completed counts{counts['jsonl']}/80 predictions and{counts['traces.jsonl']}/80 traces; no quality evaluation.
- Outputs outputs/g1-control-dev-b-gold-01.jsonl/.traces.jsonl/.run.json; --resume used.
- Plan research/lifemate/g1-confirmation-plan-01.json pins both exact commands,13 source hashes,11 model hashes,data+IDs.
- Reports g1-reservation-01.json and g1-control-launch-01.json; G1-preflight-gate-01.json passes all5 dev-A checks.
- G1 decision PENDING; CLI baseline retained;225 full tests/no skips,Ruff check+format106 files PASS.
- Recheck after1200s; FIRST compare state PID/identity/start and inspect tail -n5,counts,metadata.
- When control completes: verify80 paired records/provenance/actual calls; journal its aggregate result.
- Then launch ALREADY RESERVED candidate once using plan exact command, detach_job/launch_job --resume, purpose g1-confirmation.
- Candidate output outputs/g1-c1-dev-b-gold-01.jsonl; no candidate artifacts yet. Do not reserve/charge again.
- Freeze ALL src/lifemate through BOTH pair members: fingerprints include live source. T006 must stage externally until pair ends.
- No automatic chaining/scheduler; next T008 worker launches candidate after verifying slot release.
- After both finish: evaluate with traces; diagnose timeout-adjusted scores/bootstrap1000 seed2026; v3+legacy G1; journal both.
- Never rerun completed config/member. G1 failure means record risk and follow v3; no held-out retry.
- Default switch only after decision with regression tests,full suite,Ruff; finish criterion3 and push.
- Evidence {V}/acceptance.json,acceptance.log,unittest.log,ruff-check.log,ruff-format.log,launch-integrity.json.
- Exact launch command {V}/control-command.json; scripts/prepare.py etc within that verification directory are CPU evidence scripts.
- splits,orchestrator queue,user prompt unchanged;historical journal preserved;raw outputs ignored;no new followup tasks.
'''
assert len(handoff.splitlines())<=40
p=Path('.codex-orchestrator/handoffs/T008.md'); tmp=p.with_suffix('.tmp');tmp.write_text(handoff);os.replace(tmp,p)
atomic_write('.codex-orchestrator/results/T008.json',{'status':'WAITING','summary':f'G1 pair reserved as dev-B use2/6 and journaled. Baseline running detached (supervisor{j["pid"]}/worker{j["worker_pid"]}, {counts["jsonl"]}/80). Candidate already reserved, not started. Both-run evaluation, G1 decision and conditional default switch remain pending.225 tests and Ruff pass; reservation and launch committed/pushed.','evidence':[str(V/'acceptance.json'),str(V/'acceptance.log'),str(V/'unittest.log'),str(V/'ruff-check.log'),str(V/'ruff-format.log'),'research/lifemate/g1-confirmation-plan-01.json','research/lifemate/g1-reservation-01.json','research/lifemate/g1-control-launch-01.json','outputs/logs/g1-control-dev-b-gold-01-worker.log','commits '+run['commit']+' '+head],'recheck_after_s':1200,'followups':[]})
print(json.dumps({'status':'WAITING','criteria':{c['criterion']:c['status'] for c in acceptance['criteria']},'dev_b_uses':2,'validation_uses':0,'counts':counts,'pid':j['pid'],'worker_pid':j['worker_pid'],'commit_pushed':head,'result_written':'.codex-orchestrator/results/T008.json'}))
