import collections,hashlib,importlib.util,json,sys,time
from pathlib import Path
sys.path[:0]=['src','scripts']
from transformers import AutoTokenizer
from build_trajectories import allowed_specs
from lifemate.data import read_jsonl,make_input,tools_from_catalog
from lifemate.fewshot import FewShotBank,FewShotBackend
from lifemate.native_agent import build_messages
from lifemate.run_io import atomic_json
from render_fewshot_training import CaptureBackend
plan_path=Path('research/lifemate/v11-p-research16-plan.json');out=Path('outputs/v11-p/research16-template-audit-01.json');assert not out.exists()
root=Path('../../../Downloads/train+public_test');dataset=Path('outputs/kaggle/v6-ft-main-epoch-01/dataset')
train=read_jsonl(dataset/'train.jsonl');cfg=json.loads((dataset/'config.json').read_text());parts=json.loads((dataset/'partition.json').read_text())['partitions'];original=json.loads(Path('outputs/splits.json').read_text())
allowed=set(parts['train']);assert allowed<=set(original['partitions']['train']) and not allowed&set(parts['train-heldout'])
assert {r['source_id'] for r in train}<=allowed
spec=importlib.util.spec_from_file_location('frozen_main_completion',dataset/'completion_dataset.py');frozen=importlib.util.module_from_spec(spec);spec.loader.exec_module(frozen)
tok=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True)
loader=frozen.RawCompletionDataset(train,tok,allowed,max_seq_length=cfg['max_seq_length']);assert len(loader)==len(train)
counts=collections.Counter();errors=[];first_tokens=collections.Counter()
for i,row in enumerate(train):
 try:
  tokens,offset=loader.process(row);assert tokens[:offset]==tok.encode(row['prompt'],add_special_tokens=False)
  counts['completion_boundary_and_counts_pass']+=1;first_tokens['terminal' if row['terminal'] else 'tool_call',str(tokens[offset])]+=1
 except Exception as exc:errors.append({'id':row['id'],'stage':'raw-loader','error':str(exc)})
 if (i+1)%500==0:print('loader',i+1,flush=True)
raw={r['id']:r for r in read_jsonl(root/'train/train.jsonl') if r['id'] in allowed};catalog=tools_from_catalog(root,'train')
bank=FewShotBank('outputs/e5-fewshot-bank-v4-02');assert bank.pin==cfg['training_renderer']['bank']
first=[r for r in train if r['step']==0 and r['input_mode']=='gold'];mismatches=[]
for i,row in enumerate(first):
 item=make_input(raw[row['source_id']],'train');messages=build_messages(item)
 tools=[{'type':'function','function':s} for s in allowed_specs(item,catalog)]
 capture=CaptureBackend(tok);wrapper=FewShotBackend(capture,bank,item,source_id=row['source_id'],token_budget=2048)
 wrapper.complete(messages,256,time.monotonic()+60,tools)
 assert row['source_id'] not in wrapper.turns[0]['source_ids']
 rendered=tok.apply_chat_template(capture.messages,tools=tools,tokenize=False,add_generation_prompt=True,enable_thinking=False)
 ids=tok.apply_chat_template(capture.messages,tools=tools,tokenize=True,return_dict=False,add_generation_prompt=True,enable_thinking=False)
 exact=rendered==row['prompt'];tokens_equal=ids==tok.encode(row['prompt'],add_special_tokens=False)
 counts['gold_step0']+=1;counts['gold_step0_text_equal']+=exact;counts['gold_step0_tokens_equal']+=tokens_equal
 if not exact or not tokens_equal:mismatches.append({'id':row['id'],'text_equal':exact,'tokens_equal':tokens_equal,'current_tokens':len(ids),'frozen_tokens':row['prompt_tokens']})
 if (i+1)%100==0:print('gold',i+1,flush=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
report={'plan':str(plan_path),'plan_sha256':sha(plan_path),'script_sha256':sha(__file__),'data_sha256':sha(dataset/'train.jsonl'),'frozen_loader_sha256':sha(dataset/'completion_dataset.py'),'deploy_tokenizer_sha256':{n:sha(Path('models/v10-d-main-4bit')/n) for n in ['tokenizer.json','tokenizer_config.json','chat_template.jinja']},'samples':len(train),'counts':dict(counts),'loader_errors':errors,'prompt_mismatches':mismatches,'first_completion_token_counts':[{'kind':k[0],'token_id':int(k[1]),'count':v} for k,v in first_tokens.items()],'cpu_pass':not errors and not mismatches,'model_loaded':False,'ToolEnv_created':False,'limitation':'Exact frozen training loader/token boundary and goldfirst-turn template audit only. Does not test learned stopping bias, recurrent numerics, all later-turn prompt equivalence or ASR text quality.'}
atomic_json(out,report);print(json.dumps({k:v for k,v in report.items() if k not in ['loader_errors','prompt_mismatches']},ensure_ascii=False))
