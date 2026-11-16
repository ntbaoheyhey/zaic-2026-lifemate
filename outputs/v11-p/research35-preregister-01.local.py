import json,os
from pathlib import Path
from autopilot_state import now,atomic_write,locked
stamp=now();p=Path('research/lifemate/v11-p-research35-plan.json');assert not p.exists()
source=json.loads(Path('research/lifemate/v11-p-research34-plan.json').read_text())['source']
plan={'id':'P11-Research35','created_at':stamp,'question':'Does frozen MMR candidate reranking add material CPU overhead relative to current quota before spending a 30s Kaggle watchdog budget?','measured_trigger':'Complete gold MMR +9.248 points; current BEST has3T4timeouts. MMR reranks top32 using repeated cosine calculations; audio screen still running, no partialscore.','source':source,'method':'Disjoint train-heldout150 with299gold/cachedASR queries; same bank/eligibility. Measure candidates-only wall time for BM25/quota/MMR,3passes in rotated order; retain exact ordered-ID signatures between repeats. Report distributions and analytical cosine-call upperbound. No model, ToolEnv, optimization, policychange or CUDA latency inference.','timebox_minutes':15,'decision':'Only diagnose cost; return to terminalaudio immediately. Do not open a new quality arm or change staged policy based on this audit.'}
atomic_write(p,plan)
for target,entry in [(Path('research/lifemate/p-sources.jsonl'),{'time':stamp,'action':'reuse_verified_primary','query':plan['question'],'source':source,'scope':'MMR formula motivates repeated redundancy calculations; all performance claims must come from local benchmark, not source.'}),(Path('research/lifemate/P-FINDINGS.jsonl'),None)]:
 with locked(target):
  if entry is None:
   ids=[int(json.loads(l)['id'].split('-')[1]) for l in target.read_text().splitlines() if json.loads(l)['id'].startswith('P11-')];entry={'id':f'P11-{max(ids)+1:03}','time':stamp,'claim':'Preregister Research35: quantify frozenMMR CPUcandidate overhead on299disjoint heldout queries, prompted by goldgain and30sKaggle watchdog. No liveaudio score, model, policychange or extrapolation toCUDA.','evidence':str(p),'status':'hypothesis'}
  with target.open('a') as f:f.write(json.dumps(entry,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
p=Path('research/lifemate/P-NOW.md');s=p.read_text().replace('- Research34 xong:','- Research35 đang đo CPU MMR overhead heldout; Research34 xong:');assert len(s.splitlines())<=30;p.with_name('.P-NOW.tmp').write_text(s);os.replace(p.with_name('.P-NOW.tmp'),p)
print(plan['question'])
