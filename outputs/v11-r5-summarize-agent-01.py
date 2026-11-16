"""Final interpretation of both frozen checkpoints, never a partial score gate."""
import json
from pathlib import Path
from collections import Counter
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json,timestamp
from render_fewshot_training import verify_paths
from r11_rationalize import digest

out=Path('outputs/v11-r5-pilot-agent-decision-01.json');assert not out.exists()
control_dir=Path('outputs/v11-r5-main-h150-complete-01')
control={r['id']:r for r in read_jsonl(control_dir/'predictions.jsonl')}
exposure_path=Path('outputs/v11-r35-control-exposure-01.json')
exposure=json.loads(exposure_path.read_text());by_id={r['id']:r for r in exposure['rows']}
control_metrics={r['id']:r for r in json.loads((control_dir/'metrics.json').read_text())['details']}
paths=[exposure_path,control_dir/'predictions.jsonl',control_dir/'metrics.json']
summaries=[]
for step in [4,8]:
 path=Path(f'outputs/v11-r5-step{step}-h150-comparison-01.json');report=json.loads(path.read_text())
 verify_paths(report['input_sha256'])
 prediction_path=Path(f'outputs/v11-r5-step{step}-h150-e5-30s-01.jsonl')
 pred={r['id']:r for r in read_jsonl(prediction_path)}
 assert pred.keys()==control.keys()==by_id.keys() and len(pred)==150
 d={r['id']:r for r in report['candidate_metrics']['details']}
 assert d.keys()==control.keys() and all(x['hash_valid'] for x in d.values())
 assert report['passes_gate']==(report['paired']['delta_points']>0 and report['paired']['ci95'][0]>0)
 groups={}
 for name,ids in [('no_direct_tool_exposure',[sid for sid,x in by_id.items() if x['gold_tool_types'] and not x['prefix_tool_overlap']]),('some_direct_tool_exposure',[sid for sid,x in by_id.items() if x['prefix_tool_overlap']]),('gold_empty',[sid for sid,x in by_id.items() if not x['gold_tool_types']])]:
  deltas=[100*(d[sid]['score_with_recorded_timeouts']-control_metrics[sid]['score_with_recorded_timeouts']) for sid in ids]
  groups[name]={'samples':len(ids),'delta_points':sum(deltas)/len(ids) if ids else None,'contribution_points':sum(deltas)/150}
 summary={'step':step,'control_score':report['control_score'],'candidate_score':report['candidate_score'],'paired':report['paired'],'passes_gate':report['passes_gate'],'unchanged_call_sequences':sum(control[sid]['tool_calls']==pred[sid]['tool_calls'] for sid in pred),'timeouts':report['candidate_metrics']['timeouts'],'execution_errors':report['candidate_metrics']['execution_errors'],'exposure_groups_descriptive_only':groups,'comparison':str(path)}
 summaries.append(summary);paths.extend([path,prediction_path])
eligible=[s for s in summaries if s['passes_gate']]
selected=max(eligible,key=lambda s:(s['candidate_score'],-s['step'])) if eligible else None
report={'time':timestamp(),'status':'complete-both-predetermined-checkpoints','steps':summaries,'selected_step':selected['step'] if selected else None,'decision':'eligible-for-Kaggle-FP16-export-and-P-confirmation' if selected else 'no-checkpoint-passes-paired-agent-gate','input_sha256':{str(p):digest(p) for p in [*paths,Path(__file__)]},'scope':'Mac gold TRAINheldout150 only; sameE5/main source/model; selection by score and CIlo>0, not loss. Sparsepilot cannot isolate STaR; no fulltrain/BEST/submission. Descriptive exposure subgroups do not establish causality.'}
atomic_json(out,report)
print(json.dumps({k:report[k] for k in ['status','selected_step','decision','steps']},ensure_ascii=False))
