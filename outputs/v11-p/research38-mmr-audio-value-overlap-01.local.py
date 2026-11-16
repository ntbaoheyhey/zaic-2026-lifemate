import collections, hashlib, json, re, sys
from pathlib import Path
sys.path[:0]=['scripts','src']
from autopilot_state import atomic_write,now
from lifemate.data import read_jsonl,make_input
from lifemate.native_agent import build_messages
from lifemate.fewshot import FewShotBank
plan=Path('research/lifemate/v11-p-research38-plan.json')
score_path=Path('outputs/v11-p/v11-p-main-mmrquota-audio152-01.score.json')
score=json.loads(score_path.read_text())
cases=json.loads(Path('outputs/v11-p/research37-mmr-audio-attribution-01.details.json').read_text())
rows={r['id']:r for r in read_jsonl('../../../Downloads/train+public_test/train/train.jsonl')}
preds={r['id']:r for r in read_jsonl(score['candidate'])}
traces={r['id']:r for r in read_jsonl(Path(score['candidate']).with_suffix('.traces.jsonl'))}
control_traces={r['id']:r for r in read_jsonl(Path(score['control']).with_suffix('.traces.jsonl'))}
bank=FewShotBank('outputs/e5-fewshot-bank-v4-02');demos={r['id']:r for r in bank.examples}
def text(value):return json.dumps(value,ensure_ascii=False,sort_keys=True)
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
assert sha(score['candidate'])==score['prediction_sha256']['candidate']
assert sha(Path(score['candidate']).with_suffix('.run.json'))==score['run_sha256']['candidate']
records=[];excluded=[];checked=[]
for c in cases:
 if c['category_after']!='wrong_argument':continue
 sid=c['id'];row=rows[sid];trace=traces[sid];checked.append(sid)
 generation=[e for e in trace['trace'] if 'model_output' in e]
 turns=trace['fewshot']['turns'];assert len(generation)==len(turns)
 steps={e['step']:i for i,e in enumerate(generation)};assert len(steps)==len(turns)
 control_sources=set(control_traces[sid]['fewshot']['turns'][0]['source_ids'])
 mapping={x['audio']:x['text'] for x in trace['asr_segments']};real_context=text(build_messages(make_input(row,'train',mapping)))
 gold=row['label']['tool_calls']
 for pi,p in enumerate(preds[sid]['tool_calls']):
  candidates=[g for g in gold if g['name']==p['name']]
  if not candidates:continue
  distance=lambda g:sum(p['arguments'].get(k)!=g['arguments'].get(k) for k in p['arguments'].keys()|g['arguments'].keys())
  mind=min(map(distance,candidates));closest=[g for g in candidates if distance(g)==mind]
  if mind==0:continue
  if len(closest)!=1:excluded.append({'id':sid,'call_index':pi,'reason':'ambiguous gold pairing'});continue
  evs=[e for e in trace['trace'] if e.get('executed')==p]
  if len(evs)!=1:excluded.append({'id':sid,'call_index':pi,'reason':'ambiguous executed event'});continue
  event=evs[0];gi=steps[event['step']];turn=turns[gi]
  assert turn['prompt_tokens']==generation[gi]['prompt_tokens']
  sources=turn['source_ids'];g=closest[0]
  dt={x:text(demos[x]['messages']) for x in sources}
  prior_results=text([e['result'] for e in trace['trace'] if e.get('step',999)<event['step'] and 'result' in e])
  for key,value in p['arguments'].items():
   if value==g['arguments'].get(key):continue
   if not isinstance(value,str) or not value:
    excluded.append({'id':sid,'call_index':pi,'key':key,'reason':'non-string scalar or empty; not matched'});continue
   full=[x for x in sources if value in dt[x]]
   match=re.fullmatch(r'\d{4}-\d{2}-\d{2}T(\d{2}:\d{2}):\d{2}[+-]\d{2}:\d{2}',value)
   hhmm=match.group(1) if match else None
   times=[x for x in sources if hhmm and hhmm in dt[x]]
   records.append({'id':sid,'call_index':pi,'key':key,'tool':p['name'],'value':value,'gold':g['arguments'].get(key),
                   'former_correct':c['category_before']=='correct','generation_step':event['step'],'selected_sources':sources,
                   'exact_demo_matches':full,'exact_new_demo_matches':[x for x in full if x not in control_sources],
                   'in_real_context':value in real_context,'in_prior_tool_results':value in prior_results,
                   'hhmm':hhmm,'hhmm_demo_matches':times,'hhmm_new_demo_matches':[x for x in times if x not in control_sources],
                   'hhmm_in_real_context':bool(hhmm and hhmm in real_context)})
summary={'time':now(),'plan':str(plan),'plan_sha256':sha(plan),'score_sha256':sha(score_path),
         'wrong_argument_sources':len(checked),'string_mismatches':len(records),'string_mismatch_sources':len({r['id'] for r in records}),
         'exact_demo_match_fields':sum(bool(r['exact_demo_matches']) for r in records),
         'exact_new_demo_match_fields':sum(bool(r['exact_new_demo_matches']) for r in records),
         'in_real_context_fields':sum(r['in_real_context'] for r in records),'in_prior_tool_result_fields':sum(r['in_prior_tool_results'] for r in records),
         'iso_time_fields':sum(r['hhmm'] is not None for r in records),
         'time_hhmm_demo_matches':sum(bool(r['hhmm_demo_matches']) for r in records),
         'time_hhmm_new_demo_matches':sum(bool(r['hhmm_new_demo_matches']) for r in records),
         'excluded_counts':dict(collections.Counter(r['reason'] for r in excluded)),
         'former_correct_mismatches':[r for r in records if r['former_correct']],
         'existing_prompt_boundary':'Already says not to use demonstration data as references in a final user boundary message.',
         'limitations':['Exact substring overlap is not causal copying evidence. HH:MM overlaps are weaker and nonunique.',
                        'Only primary wrong_argument cases; string scalars with unique gold-call pairing. Other types and ties explicitly excluded.',
                        'No candidate repair, prompt mutation, model call or replay; no inference about Kaggle outcomes.']}
out=Path('outputs/v11-p/research38-mmr-audio-value-overlap-01.json');assert not out.exists() and not out.with_suffix('.details.json').exists()
atomic_write(out,summary);atomic_write(out.with_suffix('.details.json'),{'records':records,'excluded':excluded,'checked':checked})
print(json.dumps(summary,ensure_ascii=False))
