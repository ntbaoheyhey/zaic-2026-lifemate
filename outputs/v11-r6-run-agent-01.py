"""Execute only the frozen conditional TRAIN16 R6 pair, then score offline."""
import json
import os
from pathlib import Path

from diagnose_runs import paired_bootstrap
from r11_asr_agent import GuardedASRSample, visible_row
from r11_rationalize import digest
from render_fewshot_training import verify_paths
from submission_runtime import HardWatchdog
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json, timestamp


def main():
    plan_path=Path('outputs/v11-r6-agent-train16-plan-01.json')
    plan=json.loads(plan_path.read_text());verify_paths(plan['input_sha256'])
    owner=json.loads(Path('outputs/handoff/mac-model.lockdir/owner.json').read_text())
    assert owner['session']=='R' and owner['worker_pid']==os.getpid() and owner['job']==plan['job']
    assert json.loads(Path('outputs/train-state.json').read_text())['user_paused'] is False
    assert json.loads(Path(plan['r5_decision']).read_text())['status']=='complete-both-predetermined-checkpoints'
    phase1=json.loads(Path(plan['phase1_report']).read_text())
    assert phase1['status']=='complete' and phase1['samples']==16 and phase1['oracle_recovered_word_errors']>0
    assert phase1['plan_sha256']==digest('outputs/v11-r6-asr-pair-train16-plan-02.json')
    out=Path(plan['output']);assert not out.exists();out.mkdir()
    rows={r['id']:r for r in read_jsonl(Path('data/train/train.jsonl'))}
    ids=plan['ids'];selected=[rows[sid] for sid in ids]
    partition=json.loads(Path('outputs/p4-training-partition-01/manifest.json').read_text())
    heldout=json.loads(Path('outputs/v8-r-agent-heldout-150-01/manifest.json').read_text())
    assert len(ids)==len(set(ids))==16 and set(ids)<=set(partition['partitions']['train'])-set(heldout['ids'])
    worker=HardWatchdog(GuardedASRSample,plan['settings'],seconds=30,startup=120)
    # Explicit fixed arm order; hard timeouts kill/reload, never retry that sample.
    try:
        for arm in plan['arms']:
            with (out/f'{arm}.jsonl').open('x') as preds,(out/f'{arm}.traces.jsonl').open('x') as traces:
                for index,row in enumerate(selected):
                    result=worker.run({**visible_row(row),'_arm':arm},out/'attempts'/arm/f'{index:04d}')
                    pred,trace=result['prediction'],result['trace']
                    assert pred['id']==trace['id']==row['id']
                    assert trace['watchdog_seconds']==30 and trace['watchdog_kind']=='spawn-process-sigkill'
                    if not trace.get('watchdog_fired'):
                        assert trace['executed_call_count']==len(pred['tool_calls'])
                        assert [t['executed'] for t in trace['trace'] if 'executed' in t]==pred['tool_calls']
                    preds.write(json.dumps(pred,ensure_ascii=False)+'\n');preds.flush()
                    traces.write(json.dumps(trace,ensure_ascii=False)+'\n');traces.flush()
                    print(f'{arm} {index+1}/16 {row["id"]} {trace["stop_reason"]}',flush=True)
    finally:
        worker.close()
    runtime=load_runtime(Path('data'),'train');catalog=tools_from_catalog(Path('data'),'train')
    metrics={};false_empty={}
    for arm in plan['arms']:
        predictions=read_jsonl(out/f'{arm}.jsonl');traces={r['id']:r for r in read_jsonl(out/f'{arm}.traces.jsonl')}
        metrics[arm]=evaluate_train(selected,predictions,catalog,runtime,Path('data'),traces)
        assert metrics[arm]['missing_predictions']==0
        assert all(d['hash_valid'] or traces[d['id']].get('watchdog_fired') for d in metrics[arm]['details'])
        false_empty[arm]=sum(bool(rows[p['id']]['label']['tool_calls']) and not p['tool_calls'] for p in predictions)
        atomic_json(out/f'{arm}.metrics.json',metrics[arm])
    pair=paired_bootstrap(metrics['control'],metrics['alternative'])
    passes=pair['delta_points']>0 and false_empty['alternative']<=false_empty['control'] and all(metrics['alternative'][key]<=metrics['control'][key] for key in ['timeouts','execution_errors'])
    report={'time':timestamp(),'status':'complete','samples':16,'plan_sha256':digest(plan_path),'paired':pair,'control_score':metrics['control']['score_with_recorded_timeouts'],'candidate_score':metrics['alternative']['score_with_recorded_timeouts'],'false_empty':false_empty,'timeouts':{k:v['timeouts'] for k,v in metrics.items()},'execution_errors':{k:v['execution_errors'] for k,v in metrics.items()},'passes_gate':passes,'load_seconds':worker.load_seconds,'scope':'TRAIN16 sequential feasibility,not generalization. LiveASR/history/agent under30s hardwatchdog; no labels in worker rows; fullpairedheldout150 needed before P handoff.','files_sha256':{str(p):digest(p) for p in sorted(out.glob('*.json*'))}}
    atomic_json(out/'report.json',report)
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':main()
