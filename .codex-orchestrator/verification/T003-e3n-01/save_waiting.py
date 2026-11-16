import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now, update_state
from launch_job import active, process_identity
from lifemate.run_io import atomic_bytes

base = Path('.codex-orchestrator/verification/T003-e3n-01')
read = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
state = read('outputs/autopilot-state.json')
plan = read('research/lifemate/e3n-experiment-plan.json')
protected = read(base/'protected-before.json')
assert len(state['running_jobs']) == 1
job = state['running_jobs'][0]
assert job['id'] == 'E3n-dev-A-gold-01' and active(job)
assert process_identity(job['pid']) == job['identity']
assert process_identity(job['worker_pid']) == job['worker_identity']
assert job['cmd'] == plan['commands']['full']
assert all(sha(p) == digest for p,digest in plan['source_sha256'].items())
assert state['p2_v3']['new_iterations'] == 3 and state['p2_v3']['consecutive_discards'] == 2
assert state['dev_b_uses'] == 1 and state['validation_uses'] == 0
assert sha('.codex-orchestrator/queue.json') == protected['queue']
assert sha('outputs/splits.json') == protected['splits']
assert sha('research/lifemate/codex-cli-resume-prompt.md') == protected['user_prompt']
meta = read('outputs/e3n-dev-a-gold-01.run.json')
control = read('outputs/e1-native-dev-a-gold-01.run.json')
assert meta['samples'] == 152 and meta['status'] == 'running'
assert all(meta[k] == control[k] for k in ['dataset_sha256','selection_sha256','manifest_sha256','models','transcripts_sha256','mode','samples'])
reference = dict(ask_continues=False,recheck_empty_done=False,compact_tool_spec=False,normalize_arguments=False,ask_policy_fix=False)
reference.update(control['config'])
assert {k for k in reference.keys() | meta['config'].keys() if reference.get(k)!=meta['config'].get(k)} == {'output','recheck_empty_done'}
assert meta['source_sha256'] == {Path(p).name:d for p,d in plan['source_sha256'].items()}
report_path = Path('research/lifemate/e3n-launch-01.json')
assert not report_path.exists()
count = sum(1 for _ in Path(job['output']).open())
report = {'task':'T003','id':job['id'],'at':now(),'status':'running-awaiting-full-evaluation','job':job,'supervisor_log':'outputs/logs/e3n-dev-a-gold-01-supervisor.log','samples_planned':152,'completed_at_check':count,'run_json':'outputs/e3n-dev-a-gold-01.run.json','plan':'research/lifemate/e3n-experiment-plan.json','smoke':'research/lifemate/e3n-smoke-01.json','reservation':state['reserved_runs'][job['id']],'provenance':{k:meta[k] for k in ['config','commit','source_sha256','models','dataset_sha256','selection_sha256','manifest_sha256','transcripts_sha256','mode','samples','created_at']},'verified':{'pid_command_start_identity':True,'one_model_job':True,'one_factor_vs_control':True,'same_152_control_ids':True,'source_matches_plan':True,'smoke_crash_pass':True,'splits_unchanged':True,'orchestrator_queue_unchanged':True,'user_prompt_unchanged':True},'budget':{'p2_new_iterations':3,'consecutive_discards':2,'dev_b_uses':1,'validation_uses':0},'quality_decision':'pending full completion; no score or quality claim from smoke','recheck_after_s':2700}
atomic_write(report_path,report)
atomic_write(base/'full-job.json',job)
atomic_write(base/'run-at-launch.json',meta)
def update(old):
    assert old['running_jobs'][0] == job
    old['running_jobs'][0]['estimate'] = 'Approximately35-45min; recheck2700s after launch. Smoke10 took~2min; verify actual completion.'
    old['pending_experiment'].update(status='running',job_report=str(report_path),started=job['started'])
    for entry in old['queue']:
        if entry['id'] == job['id']:
            entry.update(status='running',started=job['started'],job_report=str(report_path))
    old['t003_verification'].update(status='WAITING',at=now(),job=job,launch_report=str(report_path),acceptance=str(base/'acceptance.json'),remaining='Full152 completion, evaluate/diagnose bootstrap1000, check_gates v3, summary/decision/journal/final commit',recheck_after_s=2700)
    old['progress_snapshot']={'at':now(),'jobs':[{'id':job['id'],'completed':count,'total':152,'status':'running'}]}
    old['next_step']='T003 WAITING: full E3n detached running; check PID+start/command and tail5; source immutable. After complete152: evaluate/diagnose bootstrap1000 seed2026/v3 gate; journal decision+summary+commit/push. A third discard freezes P2 C1; do not start E9/E10 before decision.'
    old['completed_steps'].append('T003-E3n-detached-launch-01')
    return old
update_state('outputs/autopilot-state.json',update)
handoff=Path('research/lifemate/HANDOFF.md')
text=handoff.read_text()
start=text.index('## Job đang chạy\n')
end=text.index('## Bước vừa xong\n')
block = '\n'.join(['## Job đang chạy',f"T003 E3n full152 RUNNING detached;supervisor{job['pid']}/worker{job['worker_pid']};start{job['started']};PID+command+start verified.",'Command: .venv-full/bin/python -m lifemate.cli infer --root /Users/bao/Downloads/train+public_test --manifest outputs/dev-ab.json --partition dev-A --backend mlx --controller native --model models/qwen3.5-4b-4bit --timeout 30 --max-tokens 256 --resume --output outputs/e3n-dev-a-gold-01.jsonl --recheck-empty-done','Worker log outputs/logs/e3n-dev-a-gold-01-worker.log;supervisor outputs/logs/e3n-dev-a-gold-01-supervisor.log;inspect tail -n5 only.','Artifacts outputs/e3n-dev-a-gold-01.jsonl + .traces.jsonl + .run.json;report e3n-launch-01.json.','Source frozen (13 files):plan e3n-experiment-plan.json;copy outputs/e3n-source-01/lifemate;do not edit while active.','T003 WAITING;recheck2700s;after152 evaluate/bootstrap1000 seed2026/v3 gate;no full score/decision yet.','E2n complete/discarded,never rerun;C1 remains best;dev-B1/6,validation0/2,discards2;P2 new3/10 reserved.',''])
text=text[:start]+block+text[end:]
text=text.replace(text.splitlines()[0],'# HANDOFF — cập nhật '+now()+', RUNNING',1)
text=text.replace('Queue orchestrator: T001/T002/T004/T006 implementation DONE;T003 E3n tiếp theo;T008 G1;queue.json chỉ đọc.','Queue orchestrator: T001/T002/T004/T006 DONE;T003 E3n WAITING detached;T008 G1 next after decision;queue.json read-only.')
text=text.replace('State: E2n complete/discarded;E3n/P4 ASR planned,chỉ khởi khi slot trống+đủ điều kiện.','State:E3n running occupies model slot;P4 ASR planned;CPU-only work allowed with immutable source.')
text=text.replace('T003:E3n smoke10 PASS;full152 ready;after full evaluate/bootstrap1000/v3 gate;third discard freezes P2.','T003:E3n smoke10 PASS;full152 running;after full evaluate/bootstrap1000/v3 gate;third discard freezes P2.')
assert len(text.splitlines()) <= 150,len(text.splitlines())
atomic_bytes(handoff,text.encode())
print(json.dumps({'status':'WAITING','job':job['id'],'pid':job['pid'],'worker_pid':job['worker_pid'],'started':job['started'],'completed':count,'total':152,'handoff_lines':len(text.splitlines()),'recheck_after_s':2700}))
