import hashlib,json,sys,time
from pathlib import Path
sys.path[:0]=['src','scripts']
from transformers import AutoTokenizer
from autopilot_state import atomic_write,now
from diagnose_v10 import selected
from lifemate.data import make_input,tools_from_catalog
from lifemate.native_agent import build_messages
from l10_dynamic_fewshot import DynamicBank
from p11_fewshot_policy import PolicyBank,PolicyBackend
from prepare_retrieval_audio import rebind_policy
from render_fewshot_training import CaptureBackend
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
report=Path('outputs/v11-p/portable-prompt-parity-01.json');assert not report.exists()
package=Path('outputs/release/pipeline-02/package');meta=json.loads((package/'package.json').read_text());spec=meta['fewshot']
local_model=Path('models/v10-d-main-4bit');deploy_model=package/meta['model_directory']
for name in ('tokenizer.json','tokenizer_config.json','chat_template.jinja'):
 assert sha(local_model/name)==sha(deploy_model/name),name
portable_bank=DynamicBank(package/spec['directory'],package/spec['original_manifest'])
config=rebind_policy(json.loads(Path('outputs/v11-p/quota-calibration-01.policy.json').read_text()),spec,portable_bank)
cal=Path('outputs/v11-p/portable-prompt-parity-01.policy.json');assert not cal.exists();atomic_write(cal,config)
banks={}
for policy in ('quota','anchor'):
 banks[policy]=[PolicyBank('outputs/e5-fewshot-bank-v4-02',policy=policy,calibration='outputs/v11-p/quota-calibration-01.policy.json' if policy=='quota' else None),PolicyBank(package/spec['directory'],package/spec['original_manifest'],policy=policy,calibration=cal if policy=='quota' else None)]
tok=AutoTokenizer.from_pretrained(local_model,local_files_only=True)
root=Path('../../../Downloads/train+public_test');rows=selected(root,'train-heldout');catalog=tools_from_catalog(root,'train')
cache=Path('outputs/p4-train-asr-01/transcripts.json');assert sha(cache)=='4d0e3d55c6b7e7d0243f340918a7f453a818e8938074896ffd6268926c90c41e'
transcripts=json.loads(cache.read_text());audit=Path('outputs/v11-p/research19-anchor-risk-01.json');queries={(r['id'],r['mode']) for r in json.loads(audit.read_text())['details']}
assert len(rows)==150 and len(queries)==299
for bs in banks.values():
 for b in bs:assert not {r['id'] for r in rows}&{r['id'] for r in b.examples}
details=[];started=time.monotonic()
for i,row in enumerate(rows,1):
 for mode in ('gold','audio'):
  if (row['id'],mode) not in queries:continue
  item=make_input(row,'train',transcripts if mode=='audio' else None)
  allowed={n for app in item['context']['installed_apps'].values() for n in app['tools']}|{'sys.ask_missing_info'}
  tools=[{'type':'function','function':{k:catalog[name][k] for k in ('name','description','parameters','returns') if k in catalog[name]}} for name in sorted(allowed) if name in catalog]
  messages=build_messages(item)
  for policy,bs in banks.items():
   rendered=[]
   for bank in bs:
    cap=CaptureBackend(tok);wrapper=PolicyBackend(cap,bank,item,source_id=row['id'],token_budget=2048)
    wrapper.complete(messages,256,time.monotonic()+60,tools)
    rendered.append((cap.messages,wrapper.turns[0]))
   assert rendered[0]==rendered[1],(row['id'],mode,policy)
   turn=rendered[0][1]
   details.append({'id':row['id'],'mode':mode,'policy':policy,'source_ids':turn['source_ids'],'prompt_tokens':turn['prompt_tokens'],'message_sha256':hashlib.sha256(json.dumps(rendered[0][0],ensure_ascii=False,sort_keys=True).encode()).hexdigest()})
 if i%30==0:print(json.dumps({'sources':i,'cases':len(details)}),flush=True)
assert len(details)==598
atomic_write(report,{'time':now(),'status':'PASS','sources':150,'queries':299,'policies':['quota','anchor'],'matched_rendered_messages_and_selections':598,'elapsed_seconds':time.monotonic()-started,'script_sha256':sha(__file__),'package_sha256':sha(package/'package.json'),'calibration_sha256':sha(cal),'audit_sha256':sha(audit),'source_runtime_pins':{p:[b.pin for b in bs] for p,bs in banks.items()},'details':details,'model_loaded':False,'ToolEnv_created':False,'quality_claim':False,'limitation':'CPU real tokenizer and actual policy rendering only; final staged CPU2/preflight4 and live Kaggle remain required. CachedASR is heldout reuse, not current ASR2 agent evidence.'})
print(json.dumps({'status':'PASS','cases':len(details),'output':str(report)}),flush=True)
