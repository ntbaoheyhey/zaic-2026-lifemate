import hashlib,json,sys,time,os,importlib.metadata
from pathlib import Path
sys.path[:0]=['src','scripts']
from transformers import AutoTokenizer
from autopilot_state import atomic_write
from datetime import datetime,timezone
def now():return datetime.now(timezone.utc).isoformat(timespec="seconds")
from diagnose_v10 import selected
from lifemate.data import make_input,tools_from_catalog
from lifemate.native_agent import build_messages
from l10_dynamic_fewshot import DynamicBank
from p11_fewshot_policy import PolicyBank,PolicyBackend
from prepare_retrieval_audio import rebind_policy
from render_fewshot_training import CaptureBackend
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
report=Path(os.environ['P23_REPORT']);assert not report.exists()
package=Path(os.environ['P3_PACKAGE']);meta=json.loads((package/'package.json').read_text());spec=meta['fewshot']
local_model=Path('models/v10-d-main-4bit');deploy_model=package/meta['model_directory']
assert sha(local_model/'chat_template.jinja')==sha(deploy_model/'chat_template.jinja')
portable_bank=DynamicBank(package/spec['directory'],package/spec['original_manifest'])
config=rebind_policy(json.loads(Path('outputs/v11-p/quota-calibration-01.policy.json').read_text()),spec,portable_bank)
cal=report.with_suffix('.policy.json');assert not cal.exists();atomic_write(cal,config)
banks={}
for policy in ('quota','anchor'):
 banks[policy]=[PolicyBank('outputs/e5-fewshot-bank-v4-02',policy=policy,calibration='outputs/v11-p/quota-calibration-01.policy.json' if policy=='quota' else None),PolicyBank(package/spec['directory'],package/spec['original_manifest'],policy=policy,calibration=cal if policy=='quota' else None)]
toks=[AutoTokenizer.from_pretrained(p,local_files_only=True,trust_remote_code=False) for p in (local_model,deploy_model)]
root=Path(os.environ['LIFEMATE_DATA_ROOT']);rows=selected(root,'train-heldout');catalog=tools_from_catalog(root,'train')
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
   for bank,tok in zip(bs,toks,strict=True):
    cap=CaptureBackend(tok);wrapper=PolicyBackend(cap,bank,item,source_id=row['id'],token_budget=2048)
    wrapper.complete(messages,256,time.monotonic()+60,tools)
    tokens=tok.apply_chat_template(cap.messages,tools=tools,tokenize=True,add_generation_prompt=True,enable_thinking=False,return_dict=False)
    rendered.append((cap.messages,wrapper.turns[0],tokens))
   assert rendered[0]==rendered[1],(row['id'],mode,policy)
   turn=rendered[0][1]
   details.append({'id':row['id'],'mode':mode,'policy':policy,'source_ids':turn['source_ids'],'prompt_tokens':turn['prompt_tokens'],'token_ids_sha256':hashlib.sha256(json.dumps(rendered[0][2],separators=(',',':')).encode()).hexdigest(),'message_sha256':hashlib.sha256(json.dumps(rendered[0][0],ensure_ascii=False,sort_keys=True).encode()).hexdigest()})
 if i%30==0:print(json.dumps({'sources':i,'cases':len(details)}),flush=True)
assert len(details)==598
prior=json.loads(Path('outputs/v11-p/portable-prompt-parity-02.json').read_text())
assert [{k:v for k,v in d.items() if k!='token_ids_sha256'} for d in details]==prior['details'], 'Pinned runtime changes rendering, selection, or token count'
atomic_write(report,{'time':now(),'status':'PASS','runtime':{k:importlib.metadata.version(k) for k in ('transformers','tokenizers')},'cross_runtime_messages_selections_token_counts_match':True,'sources':150,'queries':299,'policies':['quota','anchor'],'matched_rendered_messages_and_selections':598,'elapsed_seconds':time.monotonic()-started,'script_sha256':sha(__file__),'package_sha256':sha(package/'package.json'),'calibration_sha256':sha(cal),'audit_sha256':sha(audit),'source_runtime_pins':{p:[b.pin for b in bs] for p,bs in banks.items()},'details':details,'tokenizer_files_differ':True,'tokenizer_comparison':'Both original tokenizer artifacts loaded independently; require exact tokenIDs per case, not byte-file identity','model_loaded':False,'ToolEnv_created':False,'quality_claim':False,'limitation':'CPU real tokenizer and actual policy rendering only; final staged CPU2/preflight4 and live Kaggle remain required; canonical tokenID digests now saved; cross-runtime equality requires separate comparison. CachedASR is heldout reuse, not current ASR2 agent evidence.'})
print(json.dumps({'status':'PASS','cases':len(details),'output':str(report)}),flush=True)
