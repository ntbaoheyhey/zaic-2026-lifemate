import collections,hashlib,itertools,json,sys
from pathlib import Path
sys.path[:0]=['src','scripts']
from autopilot_state import now,atomic_write,locked,append_experiment
from diagnose_v10 import selected
from lifemate.data import make_input,tools_from_catalog
from p11_fewshot_policy import PolicyBank
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan={'id':'P11-Research25','created_at':now(),'question':'How much gold tool-name coverage is available within the fixed quota top32 candidate pool using at most3demos, before token constraints?','measured_trigger':'Frozen clf-demo arm rejected after goldcoverage305to304; MMR/quota still expose unrelated tools. Determine whether candidate pool itself caps coverage.','sources':[{'url':'https://aclanthology.org/2023.findings-emnlp.930/','authors':'Shivanshu Gupta, Matt Gardner, Sameer Singh','year':2023,'quote':'selects redundant examples while omitting important information','scope':'Motivates coverage diagnostic only, not oracle use at inference.'},{'path':'scripts/l10_dynamic_fewshot.py','sha256':sha('scripts/l10_dynamic_fewshot.py'),'quote':')[:32]'}],'method':['Reuse exact299 train-heldout gold/cachedASR controls from research24.','Enumerate unions of at most3 candidate tool-name masks in frozen quota pool; gold labels used only in this explicit oracle diagnostic.','Ignore2048 token cost to obtain an upper bound, not a feasible selection or model score. No threshold, ranking, queue, or gate change.'],'budget_minutes':45,'keep':'Descriptive ceiling only; never deploy oracle or read dev-B/validation/public.'}
pp=Path('research/lifemate/v11-p-research25-plan.json');assert not pp.exists();atomic_write(pp,plan)
with Path('research/lifemate/p-sources.jsonl').open('a') as f:f.write(json.dumps({'time':now(),'action':'local_source_reverification','query':plan['question'],'sources':plan['sources']})+'\n')
with locked('research/lifemate/P-FINDINGS.jsonl'):
 p=Path('research/lifemate/P-FINDINGS.jsonl');rows=[json.loads(x) for x in p.read_text().splitlines()];ident='P11-'+str(max(int(x['id'].split('-')[1]) for x in rows)+1).zfill(3)
 with p.open('a') as f:f.write(json.dumps({'id':ident,'time':now(),'claim':'Preregister CPU oracle coverage ceiling in fixedquota top32pool at<=3demos on299heldout queries, ignoring token budget. Descriptive only; oracle never used in inference, no new arm or gate.','evidence':str(pp),'status':'hypothesis'})+'\n')
p=Path('research/lifemate/P-NOW.md');s=p.read_text().replace('Research24 rejectCPU:goldcoverage305→304; mất2tool dùclf dự đoánđúng; P11-095.','Research25≤45ph: trầncoverage top32quota với≤3demo, bỏtokenbudget; chỉoracleCPU.');t=p.with_suffix('.tmp');t.write_text(s);t.replace(p)
source=Path('outputs/v11-p/research24-clf-demo-rerank-01.json');a=json.loads(source.read_text());prior={(r['id'],r['mode']):r for r in a['details']}
root=Path('../../../Downloads/train+public_test');rows=selected(root,'train-heldout');catalog=tools_from_catalog(root,'train');transcripts=json.loads(Path('outputs/p4-train-asr-01/transcripts.json').read_text())
bank=PolicyBank('outputs/e5-fewshot-bank-v4-02',policy='quota',calibration='outputs/v11-p/quota-calibration-01.policy.json');stats={m:collections.Counter() for m in ['gold','audio']};details=[]
for row in rows:
 for mode in ['gold','audio']:
  key=row['id'],mode
  if key not in prior:continue
  item=make_input(row,'train',transcripts if mode=='audio' else None);allowed={n for app in item['context']['installed_apps'].values() for n in app['tools']}|{'sys.ask_missing_info'}
  candidates=bank.candidates(item,allowed,row['id']);ids={r['id'] for r in candidates}
  recorded=prior[key]['arms']['quota'];assert set(recorded['ids'])<=ids
  wanted=sorted({c['name'] for c in row['label']['tool_calls']});masks=sorted({sum(1<<i for i,n in enumerate(wanted) if n in c['tool_names']) for c in candidates})
  allmask=0
  for m in masks:allmask|=m
  best=0
  for count in range(1,min(3,len(masks))+1):
   for group in itertools.combinations(masks,count):
    union=0
    for m in group:union|=m
    best=max(best,union.bit_count())
  actual=recorded['covered_names'];assert actual<=best<=allmask.bit_count()<=len(wanted)
  values={'samples':1,'wanted_names':len(wanted),'actual_covered':actual,'max3_oracle_ceiling':best,'any_number_pool_ceiling':allmask.bit_count(),'pool_missing':len(wanted)-allmask.bit_count(),'selection_token_headroom_ceiling':best-actual,'max3_binding_queries':int(best<allmask.bit_count()),'no_headroom_queries':int(best==actual)}
  stats[mode].update(values);details.append({'id':row['id'],'mode':mode,'candidate_count':len(candidates),**values})
assert len(details)==299
report={'time':now(),'plan':str(pp),'plan_sha256':sha(pp),'script_sha256':sha(__file__),'input_sha256':{str(source):sha(source)},'stats':stats,'details':details,'label_use':'Explicit train-heldout oracle diagnostic only','token_budget_enforced':False,'model_loaded':False,'ToolEnv_created':False,'decision':'descriptive-only-no-new-arm','limitation':'Upper bound on displayed gold tool-name coverage, not feasible 2048token demos or achievable agent-score gain. No tuning from oracle.'}
out=Path('outputs/v11-p/research25-pool-ceiling-01.json');assert not out.exists();atomic_write(out,report);print(json.dumps(stats))
