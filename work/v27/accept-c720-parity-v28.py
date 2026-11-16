"""Recompute v28 acceptance from retained raw outputs, producer/checker separately."""
import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/'.worktrees/ship/scripts'),str(root/'.worktrees/ship/src'),str(root/'work/v27')]
from v24_release_parity import read_rows,p30_comparison,notebook_comparison,run_binding
from v28_parity_contract import load,sha,p50_v28,valid_p50,timing_authority
from lifemate.data import load_runtime
parser=argparse.ArgumentParser();parser.add_argument('--checker',action='store_true');args=parser.parse_args()
base=root/'outputs/release/v27-g1d-c720'
src=base/('parity-evidence-v279-checker' if args.checker else 'parity-evidence-v279')
dest=base/('parity-evidence-v28-checker' if args.checker else 'parity-evidence-v28')
assert not dest.exists()
old=load(src/'parity.json')
assert old['qualified_release_sha256']==sha(base/'qualification-v279/source/release.json')
p50,p30=[read_rows(src/(m+'.jsonl'),timed=True) for m in ['p50','p30']]
traces50,traces30=[[json.loads(x) for x in (src/(m+'.traces.jsonl')).read_text().splitlines()] for m in ['p50','p30']]
reference_path=root/'outputs/public/v27.9-mon/15-g1d-c720.jsonl'
assert sha(reference_path)==old['files_sha256']['reference']=='599446b34353a7a5a9941e9ddd232b9e497baad6d548b01a33637f4c50c6718a'
reference=read_rows(reference_path,timed=False)
report=old.copy()
report['p50']=p50_v28(reference,p50,traces50)
report['p30']=p30_comparison(p50,p30,traces=traces30)
nb=root/'outputs/kaggle/v27b-c720-notebook-p0-01/collected/result/jupyter_submission.jsonl'
notebook=read_rows(nb,timed=True)
comparison=notebook_comparison(p50[:317],notebook,expected=317)
assert comparison['predictions_identical']==old['notebook']['predictions_identical']==317
for key,p in [('p50',src/'p50.jsonl'),('p30',src/'p30.jsonl'),('p30_traces',src/'p30.traces.jsonl'),('notebook',nb)]:
    assert sha(p)==old['files_sha256'][key]
for mode in ['p50','p30']:
    for shard in [0,1]:
        out=root/f'outputs/kaggle/v27b-c720-{mode}-p{shard}-01/collected'
        rows=read_rows(out/'submission.jsonl',timed=True)
        assert sha(out/'submission.run.json')==old['files_sha256'][f'{mode}_run_{shard}']
        run_binding(out/'submission.run.json',rows,old['qualified_release_sha256'],seconds=50 if mode=='p50' else 30,shard=shard)
assert valid_p50(report) and report['p30']['production_evidence_pass']
assert old['runtime_binding']['status']=='PASS' and old['notebook_execution']['all_cells_unchanged']
assert all(v['exit_code']==0 for v in old['kit_validation'].values())
# The kit CLI validates schemas, so independently replay actual prefix states here.
kit=Path.home()/'Downloads/train+public_test'
runtime=load_runtime(kit,'public_test')
replayed=[]
for mode,rows,indices in [('p50',p50,[d['index'] for d in report['p50']['differences']]),
                          ('p30',p30,[d['index'] for d in report['p30']['deadline_prefixes']])]:
    for index in indices:
        row=rows[index]
        env=runtime.ToolEnv('public_test',row['id'],root=kit)
        for call in row['tool_calls']:
            env.call(call['name'],call['arguments'])
        assert env.get_tool_calls()==row['tool_calls'] and env.get_state_hash()==row['state_hash']
        replayed.append({'mode':mode,'index':index,'id':row['id'],'state_hash_verified':True,'actual_calls':len(row['tool_calls'])})
timeouts=sum(bool(t.get('watchdog_fired') or t.get('timed_out')) for t in traces50)
slow=sum(row['time']>27500 for row in p50)
authority=timing_authority(timeouts,slow)
report.update(format='v28-full634-parity',status='PASS',acceptance_authority='codex-v28-single.md W1.2 and explicit W1.6 user choice',
    original_v279_report_sha256=sha(src/'parity.json'),prefix_state_reexecution=replayed,timing_acceptance=authority,
    timeouts_at_50s=timeouts,T4_over_27_5s=slow)
dest.mkdir()
for name in ['p50.jsonl','p30.jsonl','p50.traces.jsonl','p30.traces.jsonl','parity-p50-kit.log','parity-p30-kit.log','parity-notebook-kit.log']:
    shutil.copyfile(src/name,dest/name)
for label in ['p50','p30','notebook']:
    assert sha(dest/f'parity-{label}-kit.log')==report['kit_validation'][label]['log_sha256']
(dest/'parity.json').write_text(json.dumps(report,indent=2)+'\n')
summary=(load(src/'summary.json') if not args.checker else load(root/'outputs/handoff/v22/C/v27C-c720-full-parity-v279.json')).copy()
summary.update(time=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),verdict='GO',
    parity_report=str((dest/'parity.json').relative_to(root)),parity_sha256=sha(dest/'parity.json'),
    p50_identical=report['p50']['identical'],p50_permitted_prefixes=report['p50']['permitted_hard_timeout_prefixes'],
    timing_ship_gate_pass=authority['numeric_gate_pass'],timing_ship_gate_authorized=authority['user_approved'],
    timing_decision_sha256=authority['decision_sha256'],separate_checker=args.checker,
    prefix_states_reexecuted=len(replayed),producer_metrics_read=False,acceptance_version='v28')
target=root/'outputs/handoff/v22/C/v27C-c720-full-parity-v28.json' if args.checker else dest/'summary.json'
assert not target.exists()
target.write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps({k:summary[k] for k in ['verdict','p50_identical','p50_permitted_prefixes','notebook_identical','p30_unexpected','timeouts_at_50s','T4_over_27_5s','prefix_states_reexecuted','separate_checker']}))
