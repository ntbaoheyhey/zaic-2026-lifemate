"""Describe terminal argument errors; no inference, replay or parameter choice."""
import collections
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from autopilot_state import atomic_write, locked, now
from cuda_latency import digest
from lifemate.data import read_jsonl, select_rows, tools_from_catalog
from lifemate.evaluate import call_matches
from retrieval_public_gate import load_retrieval_reference

planpath = Path('research/lifemate/v11-p-research50-plan.json')
out = Path('outputs/v11-p/research50-argument-grounding-01.json')
assert not planpath.exists() and not out.exists()
source = {'url':'https://aclanthology.org/2025.findings-naacl.65/',
          'authors':'Jiarui Lu and colleagues / Apple', 'year':2025,
          'quote':'implicit state dependencies between tools',
          'verification':'ACL primary abstract and bibliography opened 2026-11-05; lines59/68/92',
          'scope':'Motivates separating state grounding from canonicalization; does not explain LifeMate errors or prove a fix.'}
plan = {'id':'P11-Research50','time':now(),
        'question':'Among the36 terminal Kaggle MMR primary argument-error cases, which mismatching fields are temporal, reference IDs, numeric, or free text, and was the gold value already exposed before the call?',
        'trigger':'Research44 residual36wrongargument; subtype19normalization/12time/3number/2entity is too coarse to prioritize future train-only work.',
        'source':source,'timebox_minutes':45,
        'method':'Frozen36cases only; official call_matches then unique nearest same-tool raw-field alignment. Exclude ties/ambiguous trace events. Describe each raw field discrepancy via schema x-ref/ID, ISO temporal, number, enum, text, container. Check exact typed scalar/string membership in request/history/context and earlier recorded tool results; never count current/future result. UTC comparison for two aware ISO timestamps. No rerun or score counterfactual.',
        'limitations':['Field overlaps are descriptive, not proof of model access/causality; fuzzy text and default fields may be scoring-equivalent.',
                        'Ambiguous call alignments are excluded and enumerated; no devA-informed repair or data recipe change.',
                        'No model, ToolEnv, new run journal, public/devB/validation input.'],
        'status':'preregistered-before-result'}
atomic_write(planpath,plan)
with locked('research/lifemate/p-sources.jsonl'):
    with Path('research/lifemate/p-sources.jsonl').open('a') as f:
        f.write(json.dumps({'time':now(),'action':'primary_source_verified','query':plan['question'],'source':source,'plan':str(planpath)})+'\n')
with locked('research/lifemate/P-FINDINGS.jsonl'):
    with Path('research/lifemate/P-FINDINGS.jsonl').open('a') as f:
        f.write(json.dumps({'id':'P11-192','time':now(),'claim':'Preregister Research50 argument-grounding diagnosis on terminal36KaggleMMR cases, with verified Lu etal2025 ToolSandbox source. Schema field categories and prior-value exposure only; no model/replay/tuning. Precleanup772unittest PASS after adding required PYTHONPATH; first attempt failed3moduleimports, no code change.','evidence':[str(planpath),'outputs/v11-p/pipeline03-precleanup-unittest-01.log','outputs/v11-p/pipeline03-precleanup-unittest-02.log'],'status':'hypothesis'})+'\n')
job = Path('outputs/kaggle/v11-p-retrieval-a152-01')
run, reference = load_retrieval_reference(job, job/'score-01.json','main-mmr-quota')
predpath = job/'results/paired-retrieval/audio152-main-mmr-quota.jsonl'
tracepath = predpath.with_suffix('.traces.jsonl')
preds = {x['id']:x for x in read_jsonl(predpath)}
traces = {x['id']:x for x in read_jsonl(tracepath)}
root = Path('../../../Downloads/train+public_test')
rows = {x['id']:x for x in select_rows(root,'train','outputs/dev-ab.json','dev-A')}
catalog = tools_from_catalog(root,'train')
priorpath = Path('outputs/v11-p/research44-kaggle-attribution-01.details.json')
prior = {x['id']:x for x in json.loads(priorpath.read_text())}
assert len(rows)==152 and rows.keys()==preds.keys()==traces.keys()==prior.keys()
checked = [sid for sid in rows if prior[sid]['categories'][1]=='wrong_argument']
assert len(checked)==36

def scalar_values(value):
    if isinstance(value,dict):
        return [s for v in value.values() for s in scalar_values(v)]
    if isinstance(value,list):
        return [s for v in value for s in scalar_values(v)]
    return [value]

def exposure(value, content):
    if value is None or isinstance(value,(dict,list)):
        return None
    leaves=scalar_values(content)
    if isinstance(value,str):
        return bool(value) and any(isinstance(s,str) and value in s for s in leaves)
    return any(type(s) is type(value) and s==value for s in leaves)

def field_kind(key, schema, predicted, gold):
    if schema.get('x-ref') or key.endswith(('_id','_ids')) or key=='id':
        return 'reference_id'
    if any(isinstance(x,str) and re.match(r'^\d{4}-\d{2}-\d{2}(T|$)',x) for x in [predicted,gold]):
        return 'temporal_iso'
    if schema.get('type') in ('integer','number'):
        return 'number'
    if 'enum' in schema:
        return 'enum'
    if schema.get('type') in ('object','array'):
        return 'container'
    if schema.get('type')=='boolean':
        return 'boolean'
    return 'text_or_other'

records, excluded, audited = [], [], []
for sid in checked:
    row, trace = rows[sid], traces[sid]
    asr = {e['audio']:e['text'] for e in trace.get('asr_segments',[])}
    request = asr.get(row['audio'])
    history = [asr.get(h.get('audio')) if h.get('role')=='user' else h.get('text') for h in row.get('history',[])]
    for pi,p in enumerate(preds[sid]['tool_calls']):
        golds=[g for g in row['label']['tool_calls'] if g['name']==p['name']]
        if not golds or any(call_matches(p,g,catalog) for g in golds):
            continue
        distance=lambda g:sum(p['arguments'].get(k)!=g['arguments'].get(k) for k in p['arguments'].keys()|g['arguments'].keys())
        closest=[g for g in golds if distance(g)==min(map(distance,golds))]
        if len(closest)!=1:
            excluded.append({'id':sid,'call_index':pi,'reason':'ambiguous_same_tool_gold_alignment'});continue
        events=[(i,e) for i,e in enumerate(trace.get('trace',[])) if e.get('executed')==p]
        if len(events)!=1:
            excluded.append({'id':sid,'call_index':pi,'reason':'ambiguous_executed_event'});continue
        ei,event=events[0];g=closest[0]
        earlier=[e['result'] for e in trace['trace'][:ei] if 'result' in e]
        audited.append({'id':sid,'call_index':pi,'tool':p['name'],'generation_step':event['step']})
        props=catalog[p['name']]['parameters'].get('properties',{})
        for key in sorted(p['arguments'].keys()|g['arguments'].keys()):
            pv,gv=p['arguments'].get(key),g['arguments'].get(key)
            if pv==gv:continue
            kind=field_kind(key,props.get(key,{}),pv,gv)
            record={'id':sid,'call_index':pi,'tool':p['name'],'key':key,'kind':kind,
                    'predicted':pv,'gold':gv,'schema':props.get(key,{}),
                    'predicted_key_present':key in p['arguments'],'gold_key_present':key in g['arguments'],
                    'gold_in_asr_request':exposure(gv,request),'gold_in_asr_history':exposure(gv,history),
                    'gold_in_input_context':exposure(gv,row['context']),
                    'gold_in_prior_tool_results':exposure(gv,earlier),
                    'predicted_in_prior_tool_results':exposure(pv,earlier),
                    'gold_in_gold_request':exposure(gv,row['audio_text']),
                    'asr_request_available':request is not None,
                    'primary_subtype':prior[sid]['subtypes'][1]}
            if kind=='temporal_iso':
                try:a,b=datetime.fromisoformat(pv),datetime.fromisoformat(gv)
                except (TypeError,ValueError):record['temporal_comparison']='missing_or_unparseable'
                else:
                    if a.tzinfo is None or b.tzinfo is None:record['temporal_comparison']='naive_not_comparable'
                    else:
                        sec=(a.astimezone(timezone.utc)-b.astimezone(timezone.utc)).total_seconds()
                        record.update(temporal_comparison='same_instant' if sec==0 else 'different_instant',delta_seconds=sec)
            records.append(record)
summary={'time':now(),'plan':str(planpath),'plan_sha256':digest(planpath),
         'prediction_sha256':digest(predpath),'trace_sha256':digest(tracepath),'taxonomy_sha256':digest(priorpath),
         'wrong_argument_sources':len(checked),'audited_calls':len(audited),
         'field_mismatches':len(records),'field_mismatch_sources':len({r['id'] for r in records}),
         'fields_by_kind':dict(collections.Counter(r['kind'] for r in records)),
         'sources_by_kind':{k:len({r['id'] for r in records if r['kind']==k}) for k in sorted({r['kind'] for r in records})},
         'prior_result_exposure_by_kind':{k:sum(r['gold_in_prior_tool_results'] is True for r in records if r['kind']==k) for k in sorted({r['kind'] for r in records})},
         'context_exposure_by_kind':{k:sum(r['gold_in_input_context'] is True for r in records if r['kind']==k) for k in sorted({r['kind'] for r in records})},
         'temporal_comparison':dict(collections.Counter(r['temporal_comparison'] for r in records if r['kind']=='temporal_iso')),
         'excluded':dict(collections.Counter(r['reason'] for r in excluded)),
         'agent_model_loaded':False,'ToolEnv_created':False,'limits':plan['limitations']}
atomic_write(out.with_suffix('.details.json'),{'records':records,'excluded':excluded,'audited':audited,'checked':checked})
atomic_write(out,summary)
print(json.dumps(summary,ensure_ascii=False))
