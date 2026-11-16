import base64
import hashlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from transformers import AutoTokenizer
from p11_mmr_quota import MMRQuotaBank
from lifemate.data import make_input
from lifemate.fewshot import FewShotBackend
from lifemate.native_agent import build_messages

out=Path('work/v2010-demo-transfer/exact-feasibility.json')
assert not out.exists()
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan=json.loads(Path('kaggle/jobs/v20-i13-lr-b-01/plan.local.json').read_text())
decode=lambda p:base64.b64decode(plan['files'][p])
cfg=json.loads(decode('bundle/config.json'))
eval_cfg=json.loads(decode('bundle/evaluation/config.json'))
visible={r['id']:r for r in map(json.loads,decode('bundle/evaluation/data/train/train.jsonl').splitlines())}
catalog_raw=json.loads(decode('bundle/evaluation/data/train/train_tools_catalog.json'))
catalog={t['name']:t for a in catalog_raw['apps'] for t in a['tools']}
bank_dir=Path('outputs/handoff/v18/w1-a035-release/package/data/fewshot')
original=bank_dir.parent/'train-membership.json'
bank=MMRQuotaBank(bank_dir,original)
assert not set(r['id'] for r in bank.examples)&set(cfg['excluded_ancestry'])
model=Path('work/v2010-demo-transfer/exact-tokenizer')
tokenizer=AutoTokenizer.from_pretrained(model,local_files_only=True)
provenance=json.loads(Path('outputs/kaggle/v20-i13-lr-b-01/collected/input-provenance.json').read_text())
tokenizer_names=[p for p in provenance['base_pins'] if p.startswith(('tokenizer','vocab','merges','special_tokens','chat_template'))]
parity={p:(model/p).exists() and sha(model/p)==provenance['base_pins'][p] for p in tokenizer_names}
class Backend:
 context_limit=16384
 def complete(self,messages,max_tokens,deadline,tools=None):return None
backend=Backend();backend.tokenizer=tokenizer
samples=[]
for sid in eval_cfg['panels']['h50']:
 item=make_input(visible[sid],'train')
 allowed={n for app in item['context']['installed_apps'].values() for n in app['tools']}|{'sys.ask_missing_info'}
 tools=[{'type':'function','function':{k:catalog[name][k] for k in ('name','description','parameters','returns') if k in catalog[name]}} for name in sorted(allowed) if name in catalog]
 messages=build_messages(item,partial_capability_prompt=True)
 wrapper=FewShotBackend(backend,bank,item,source_id=sid,token_budget=2048)
 start=time.monotonic();wrapper.complete(messages,256,start+30,tools=tools)
 row=wrapper.statistics()['turns'][0]
 assert row['additional_tokens']<=2048 and row['prompt_tokens']+256<=16384
 assert not set(row['source_ids'])&set(cfg['excluded_ancestry'])
 samples.append({'id':sid,**row,'cpu_selection_seconds':time.monotonic()-start})
report={'time':datetime.now().astimezone().isoformat(),'bank_rows':len(bank.examples),'heldout_ancestry_overlap':0,'bank_pins':bank.pin,'bank_directory':str(bank_dir),'original_manifest':str(original),'tokenizer_base_byte_parity':parity,'sample_count':len(samples),'samples_with_at_least_two_demos':sum(r['examples']>=2 for r in samples),'max_extra_tokens':max(r['additional_tokens'] for r in samples),'max_prompt_tokens':max(r['prompt_tokens'] for r in samples),'max_cpu_selection_seconds':max(r['cpu_selection_seconds'] for r in samples),'model_inference':False,'gpu_hours':0,'rows':samples}
out.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('rows','bank_pins')}))
