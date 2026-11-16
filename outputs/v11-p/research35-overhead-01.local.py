import hashlib,json,statistics,time
from pathlib import Path
from autopilot_state import now,atomic_write
from diagnose_v10 import selected
from lifemate.data import make_input
from l10_dynamic_fewshot import DynamicBank
from p11_fewshot_policy import PolicyBank
from p11_mmr_quota import MMRQuotaBank
base=Path('outputs/v11-p');out=base/'research35-overhead-01.json';assert not out.exists()
root=Path('../../../Downloads/train+public_test');rows=selected(root,'train-heldout');assert len(rows)==150
transcripts=json.loads(Path('outputs/p4-train-asr-01/transcripts.json').read_text());valid={(r['id'],r['mode']) for r in json.loads((base/'research19-anchor-risk-01.json').read_text())['details']}
bankpath='outputs/e5-fewshot-bank-v4-02'
banks={'bm25':DynamicBank(bankpath),'quota':PolicyBank(bankpath,policy='quota',calibration=base/'quota-calibration-01.policy.json'),'mmr':MMRQuotaBank(bankpath)}
assert all(not {r['id'] for r in rows}&{r['id'] for r in b.examples} for b in banks.values())
queries=[]
for row in rows:
 for mode in ['gold','audio']:
  if (row['id'],mode) not in valid:continue
  item=make_input(row,'train',transcripts if mode=='audio' else None);allowed={n for app in item['context']['installed_apps'].values() for n in app['tools']}|{'sys.ask_missing_info'};queries.append((row['id'],mode,item,allowed))
assert len(queries)==299
measures=[];signatures={};started=time.monotonic()
for repeat in range(3):
 for index,(sid,mode,item,allowed) in enumerate(queries):
  names=list(banks);rotation=(index+repeat)%len(names);names=names[rotation:]+names[:rotation]
  for name in names:
   begin=time.perf_counter();result=banks[name].candidates(item,allowed,sid);elapsed=time.perf_counter()-begin
   signature=[x['id'] for x in result];key=(sid,mode,name)
   if repeat:assert signatures[key]==signature
   else:signatures[key]=signature
   measures.append({'id':sid,'mode':mode,'policy':name,'repeat':repeat,'seconds':elapsed,'candidates':len(result)})
 print(json.dumps({'repeat':repeat+1,'calls':len(measures)}),flush=True)
def describe(values):
 s=sorted(values);return {'n':len(s),'mean_ms':statistics.mean(s)*1000,'p50_ms':statistics.median(s)*1000,'p95_ms':s[int(.95*(len(s)-1))]*1000,'max_ms':max(s)*1000}
summary={name:describe([r['seconds'] for r in measures if r['policy']==name]) for name in banks}
report={'time':now(),'plan':'research/lifemate/v11-p-research35-plan.json','queries':299,'source_samples':150,'calls':len(measures),'passes':3,'selection_reproducible':True,'summary':summary,'all_policy_pins':{k:b.pin for k,b in banks.items()},'full32_MMR_cosine_calls':32*31*33//6,'elapsed_seconds':time.monotonic()-started,'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'model_loaded':False,'ToolEnv_created':False,'quality_claim':False,'limitation':'Candidate ranking only, not tokenization or LLM inference. Host CPU measured concurrently with a Mac model; no isolated performance claim, CUDA latency estimate or A30 inference. No selector/code changed.','details':measures}
atomic_write(out,report);print(json.dumps(summary),flush=True)
