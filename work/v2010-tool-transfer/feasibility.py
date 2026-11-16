import base64,hashlib,json,sys
from pathlib import Path
from datetime import datetime
sys.path[:0]=['scripts','src']
from transformers import AutoTokenizer
from lifemate.data import make_input
from lifemate.native_agent import build_messages
p=Path('work/v2010-tool-transfer');out=p/'feasibility.json';assert not out.exists()
load=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
meta=load(p/'model-info.json');blobs=load(p/'model-blobs.json');adapter=load(p/'adapter_config.json')
assert meta['sha']==blobs['sha']=='2775d1071c2ce584d9907c5e89cdca619c7ba0ff'
assert meta['lastModified']<'2026-10-26' and meta['cardData']['license']=='mit'
assert adapter['base_model_name_or_path']=='Qwen/Qwen3-4B-Instruct-2507'
assert adapter['r']==16 and adapter['lora_alpha']==32 and adapter['modules_to_save'] is None
assert set(adapter['target_modules'])=={'q_proj','k_proj','v_proj','o_proj','gate_proj','up_proj','down_proj'}
base=AutoTokenizer.from_pretrained('work/v2010-demo-transfer/exact-tokenizer',local_files_only=True)
external=AutoTokenizer.from_pretrained(p,local_files_only=True)
assert base.get_vocab()==external.get_vocab()
assert base.eos_token_id==external.eos_token_id and base.pad_token_id==external.pad_token_id
plan=load('kaggle/jobs/v20-i13-lr-b-01/plan.local.json');decode=lambda n:base64.b64decode(plan['files'][n])
eval_cfg=json.loads(decode('bundle/evaluation/config.json'));raw={r['id']:r for r in map(json.loads,decode('bundle/evaluation/data/train/train.jsonl').splitlines())}
cat=json.loads(decode('bundle/evaluation/data/train/train_tools_catalog.json'));catalog={t['name']:t for app in cat['apps'] for t in app['tools']}
rows=[]
for sid in eval_cfg['panels']['h50']:
 item=make_input(raw[sid],'train');allowed={n for a in item['context']['installed_apps'].values() for n in a['tools']}|{'sys.ask_missing_info'}
 tools=[{'type':'function','function':{k:catalog[n][k] for k in ('name','description','parameters','returns') if k in catalog[n]}} for n in sorted(allowed) if n in catalog]
 messages=build_messages(item,partial_capability_prompt=True)
 text=base.apply_chat_template(messages,tools=tools,tokenize=False,add_generation_prompt=True)
 other=external.apply_chat_template(messages,tools=tools,tokenize=False,add_generation_prompt=True)
 a=base.encode(text,add_special_tokens=False);b=external.encode(other,add_special_tokens=False)
 assert text==other and a==b and text.endswith('<|im_start|>assistant\n')
 assert len(a)+256<=16384
 rows.append({'id':sid,'prompt_tokens':len(a),'text_sha256':hashlib.sha256(text.encode()).hexdigest(),'token_ids_sha256':hashlib.sha256(json.dumps(a).encode()).hexdigest()})
weights=next(f for f in blobs['siblings'] if f['rfilename']=='adapter_model.safetensors')
report={'time':datetime.now().astimezone().isoformat(),'status':'PASS_CPU_ELIGIBILITY','adapter_id':meta['id'],'adapter_revision':meta['sha'],'last_modified':meta['lastModified'],'model_licence':'MIT metadata; retain author attribution','base_licence':'Apache-2.0','dataset_licence':'CC-BY-4.0; retain APIGen attribution','adapter_sha256':{'adapter_config.json':sha(p/'adapter_config.json'),'adapter_model.safetensors':weights['lfs']['sha256']},'adapter_bytes':weights['size'],'vocabulary_parity':True,'prompt_and_token_parity':len(rows),'no_thinking_suffix':True,'base_tokenizer_template_sha256':hashlib.sha256(base.chat_template.encode()).hexdigest(),'adapter_template_sha256':hashlib.sha256(external.chat_template.encode()).hexdigest(),'max_prompt_tokens':max(r['prompt_tokens'] for r in rows),'lm_head_adapted':False,'requires_projection_only_merge':True,'quality_measured':False,'model_inference':False,'local_weights_downloaded':False,'gpu_hours':0,'rows':rows}
out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('rows','adapter_sha256')}))
