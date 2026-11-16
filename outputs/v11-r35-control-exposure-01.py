"""Descriptive frozen-control audit; no new inference or data selection."""
import json
from collections import Counter
from pathlib import Path
from lifemate.data import read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json, timestamp
from diagnose_runs import taxonomy
from r11_rationalize import digest

out=Path('outputs/v11-r35-control-exposure-01.json')
assert not out.exists()
paths=[Path('outputs/v11-r5-main-h150-complete-01')/name for name in ('metrics.json','predictions.jsonl','traces.jsonl')]
metrics=json.loads(paths[0].read_text())
pred={r['id']:r for r in read_jsonl(paths[1])}
traces={r['id']:r for r in read_jsonl(paths[2])}
raw={r['id']:r for r in read_jsonl(Path('data/train/train.jsonl')) if r['id'] in pred}
catalog=tools_from_catalog(Path('data'),'train')
exp_path=Path('outputs/v11-r31-supervision-coverage-01.json')
exp=json.loads(exp_path.read_text())
assert len(raw)==len(pred)==len(traces)==metrics['samples']==150
counts=Counter(); coverage=Counter(); missing_tools=Counter(); seen_tools=Counter(); rows=[]
pt=set(exp['prefix32']['tool_target_counts']);pf=set(exp['prefix32']['argument_field_counts'])
ft=set(exp['full']['tool_target_counts']);ff=set(exp['full']['argument_field_counts'])
for d in metrics['details']:
 sid=d['id'];r=raw[sid];calls=r['label']['tool_calls']
 flags,optional,wrong=taxonomy(r,pred[sid],d,traces[sid],catalog)
 bad=d['score_with_recorded_timeouts']<1
 names={c['name'] for c in calls}
 fields={c['name']+'.'+k for c in calls for k in c.get('arguments',{})}
 if bad:counts.update(flags)
 for group in ['all']+(['imperfect'] if bad else ['perfect']):
  coverage[group+'.samples']+=1
  coverage[group+'.gold_action']+=bool(calls)
  coverage[group+'.gold_empty']+=not calls
  coverage[group+'.any_tool_exposed']+=bool(names&pt)
  coverage[group+'.all_tools_exposed']+=bool(names) and names<=pt
  coverage[group+'.no_tool_exposed']+=bool(names) and not names&pt
  coverage[group+'.all_tools_full_mix']+=bool(names) and names<=ft
  coverage[group+'.any_field_exposed']+=bool(fields&pf)
  coverage[group+'.all_fields_exposed']+=bool(fields) and fields<=pf
  coverage[group+'.gold_tool_instances']+=len(calls)
  coverage[group+'.exposed_tool_instances']+=sum(c['name'] in pt for c in calls)
 if bad:
  missing_tools.update(names-pt); seen_tools.update(names&pt)
 rows.append({'id':sid,'score':d['score_with_recorded_timeouts'],'heuristic_flags':flags,'gold_tool_types':len(names),'prefix_tool_overlap':len(names&pt),'gold_argument_keys':len(fields),'prefix_field_overlap':len(fields&pf),'full_mix_tool_overlap':len(names&ft)})
report={'time':timestamp(),'samples':150,'control_score':metrics['score_with_recorded_timeouts'],'coverage':dict(coverage),'imperfect_heuristic_flags':dict(counts),'imperfect_unexposed_tool_demand':dict(missing_tools),'imperfect_exposed_tool_demand':dict(seen_tools),'input_sha256':{str(p):digest(p) for p in [*paths,exp_path,Path(__file__)]},'rows':rows,'scope':'Descriptive exact target-name/key exposure only; pretrained and main knowledge not measured. Heuristic flags overlap and are not causal error labels. No recipe/seed/threshold changes or new inference.'}
atomic_json(out,report)
print(json.dumps({k:report[k] for k in ('samples','control_score','coverage','imperfect_heuristic_flags')},ensure_ascii=False))
