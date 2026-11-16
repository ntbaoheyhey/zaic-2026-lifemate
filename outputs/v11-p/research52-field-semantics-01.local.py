"""Audit existing field diagnoses under the exact local proxy, without execution."""
import collections
import copy
import json
import os
import tempfile
from pathlib import Path
from autopilot_state import atomic_write, locked, now
from cuda_latency import digest
from lifemate.data import read_jsonl, tools_from_catalog
from lifemate.evaluate import call_matches, token_f1

planpath=Path('research/lifemate/v11-p-research52-plan.json')
out=Path('outputs/v11-p/research52-field-semantics-01.json')
assert not planpath.exists() and not out.exists()
priorpath=Path('outputs/v11-p/research50-argument-grounding-01.details.json')
source=json.loads(Path('research/lifemate/v11-p-research50-plan.json').read_text())['source']
plan={'id':'P11-Research52','time':now(),'timebox_minutes':45,
      'question':'How many of Research50 raw field discrepancies pass the unchanged local call-matching semantics, and which failures are key presence, fuzzy text, or exact typed values?',
      'trigger':'Research50 has30text/52rawfield differences; raw inequality cannot isolate proxy-call mismatch and says nothing about final-state equivalence.',
      'source':source,'local_primary_source':'src/lifemate/evaluate.py',
      'method':'Read the52existing field records only. Project each field preserving key presence and apply unchanged call_matches; reconstruct its original nonmatching call. Count result/request exposure by semantic class. No replay, mutation, oracle score, parameter or threshold choice.',
      'constraints':['Local train proxy only, not official BTC scorer. Research50 wording official call_matches was inaccurate; its measured results remain raw descriptive counts.',
                     'Field equivalence under call matching does not imply equal final state; no recoverable-point estimate.',
                     'Ambiguous Research50 call alignments remain excluded. No devA rows copied to training, no model/ToolEnv/public/devB/validation.'],
      'status':'preregistered-before-result'}
atomic_write(planpath,plan)
with locked('research/lifemate/p-sources.jsonl'):
 with Path('research/lifemate/p-sources.jsonl').open('a') as f:f.write(json.dumps({'time':now(),'action':'reuse_verified_primary_source_and_local_scorer','query':plan['question'],'source':source,'local_source':plan['local_primary_source'],'plan':str(planpath)})+'\n')
with locked('research/lifemate/P-FINDINGS.jsonl'):
 with Path('research/lifemate/P-FINDINGS.jsonl').open('a') as f:f.write(json.dumps({'id':'P11-199','time':now(),'claim':'Preregister Research52 to separate raw-field inequality from unchanged local proxy call semantics. Correct Research50 terminology: call_matches is local proxy, not official BTC scorer. No inference, replay, scorecounterfactual, repair or threshold change.','evidence':str(planpath),'status':'hypothesis'})+'\n')
p=Path('research/lifemate/P-NOW.md')
with locked(p):
 s=p.read_text().replace('- Research51:', '- Research52 đang làm:52rawfield lệch có bao nhiêu lệch theo proxycall? Không replay/sửa/tuning. Research51:')
 assert len(s.splitlines())<=30
 fd,tmp=tempfile.mkstemp(dir=p.parent,prefix='.'+p.name)
 with os.fdopen(fd,'w') as f:f.write(s);f.flush();os.fsync(f.fileno())
 os.replace(tmp,p)
prior=json.loads(priorpath.read_text());records=prior['records'];assert len(records)==52
root=Path('../../../Downloads/train+public_test');catalog=tools_from_catalog(root,'train')
predpath=Path('outputs/kaggle/v11-p-retrieval-a152-01/results/paired-retrieval/audio152-main-mmr-quota.jsonl')
preds={r['id']:r for r in read_jsonl(predpath)}
bycall=collections.defaultdict(list)
for r in records:bycall[r['id'],r['call_index']].append(r)
assert len(bycall)==41
for (sid,i),fields in bycall.items():
 p=preds[sid]['tool_calls'][i];g=copy.deepcopy(p)
 for r in fields:
  k=r['key'];assert p['name']==r['tool'] and (k in p['arguments'])==r['predicted_key_present']
  assert p['arguments'].get(k)==r['predicted']
  if r['gold_key_present']:g['arguments'][k]=r['gold']
  else:g['arguments'].pop(k,None)
 assert not call_matches(p,g,catalog),(sid,i)
output=[]
for r in records:
 k=r['key'];p={'name':r['tool'],'arguments':{k:r['predicted']} if r['predicted_key_present'] else {}}
 g={'name':r['tool'],'arguments':{k:r['gold']} if r['gold_key_present'] else {}}
 equal=call_matches(p,g,catalog)
 if r['predicted_key_present']!=r['gold_key_present']:kind='key_presence'
 elif r['schema'].get('x-match')=='fuzzy':kind='fuzzy_pass' if equal else 'fuzzy_fail'
 else:kind='exact_pass' if equal else 'exact_fail'
 output.append({**r,'proxy_field_matches':equal,'proxy_semantic_class':kind,
                'fuzzy_token_f1':token_f1(r['predicted'],r['gold']) if r['schema'].get('x-match')=='fuzzy' else None})
summary={'time':now(),'plan':str(planpath),'plan_sha256':digest(planpath),'script_sha256':digest(__file__),
         'prior_details_sha256':digest(priorpath),'local_proxy_sha256':digest('src/lifemate/evaluate.py'),
         'raw_fields':len(output),'reconstructed_nonmatching_calls':len(bycall),
         'semantic_classes':dict(collections.Counter(r['proxy_semantic_class'] for r in output)),
         'field_kinds':{k:dict(collections.Counter(r['proxy_semantic_class'] for r in output if r['kind']==k)) for k in sorted({r['kind'] for r in output})},
         'nonmatching_prior_result_exposure_by_kind':dict(collections.Counter(r['kind'] for r in output if not r['proxy_field_matches'] and r['gold_in_prior_tool_results'] is True)),
         'nonmatching_text_exposure':{k:sum(r[k] is True for r in output if r['kind']=='text_or_other' and not r['proxy_field_matches']) for k in ['gold_in_asr_request','gold_in_asr_history','gold_in_prior_tool_results','gold_in_gold_request']},
         'model_loaded':False,'ToolEnv_created':False,'score_counterfactual':False,'limits':plan['constraints']}
atomic_write(out.with_suffix('.details.json'),output);atomic_write(out,summary)
print(json.dumps(summary,ensure_ascii=False))
