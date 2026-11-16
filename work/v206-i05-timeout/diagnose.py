import datetime,hashlib,json,statistics,sys
from pathlib import Path
sys.path[:0]=['src','scripts']
from transformers import AutoTokenizer
out=Path('work/v206-i05-timeout');dest=out/'diagnosis.json';assert not dest.exists()
rows=[json.loads(s) for s in Path('outputs/handoff/v20/g0-data-03/G0-B.jsonl').read_text().splitlines()]
tok=AutoTokenizer.from_pretrained('work/v206-i05/tokenizer',local_files_only=True)
template=tok.chat_template
marker="{{- '<|im_start|>assistant\\n' }}"
assert template.count(marker)==1 and 'enable_thinking' not in template
fixed=template.replace(marker,marker+"\n    {%- if enable_thinking is defined and enable_thinking is false %}\n        {{- '<think>\\n\\n</think>\\n\\n' }}\n    {%- endif %}")
count=0;max_before=0;max_after=0
for row in rows:
 for span in row['spans']:
  messages=row['messages'][:span['message_index']]
  kwargs={'conversation':messages,'tools':row['tools'],'add_generation_prompt':True,'tokenize':False}
  tok.chat_template=template
  a=tok.apply_chat_template(**kwargs,enable_thinking=False)
  b=tok.apply_chat_template(**kwargs,enable_thinking=True)
  assert a==b and a.endswith('<|im_start|>assistant\n')
  tok.chat_template=fixed
  c=tok.apply_chat_template(**kwargs,enable_thinking=False)
  d=tok.apply_chat_template(**kwargs,enable_thinking=True)
  assert d==a and c==a+'<think>\n\n</think>\n\n'
  x=tok.encode(a,add_special_tokens=False);y=tok.encode(c,add_special_tokens=False)
  assert y[:len(x)]==x and len(y)-len(x)==4
  assert len(y)+256<=16384
  max_before=max(max_before,len(x));max_after=max(max_after,len(y));count+=1
collected=Path('outputs/kaggle/v20-i05-specialist-h50-01/collected')
loads=[]
for p in collected.glob('shard-*/h50.run.json'):loads.extend(json.loads(p.read_text())['model_load_seconds'])
report={'time':datetime.datetime.now().astimezone().isoformat(),'job':'v20-i05-specialist-h50-01','source':'pinned tokenizer plus existing logs, no inference','train_sources':len(rows),'prefixes_checked':count,'native_false_equals_true':count,'native_template_has_enable_thinking_branch':False,'repaired_false_suffix':'<think>\n\n</think>\n\n','repair_only_adds_four_tokens':True,'repair_true_equals_native':True,'max_original_prompt_tokens':max_before,'max_repaired_prompt_tokens':max_after,'native_template_sha256':hashlib.sha256(template.encode()).hexdigest(),'repair_template_sha256':hashlib.sha256(fixed.encode()).hexdigest(),'model_loads':len(loads),'median_reload_seconds':statistics.median(loads),'first_token_latency_or_generated_text_saved':False,'confirmed_defect':'The shared enable_thinking=False contract is ignored by this pinned specialist template.','timeout_causality':'UNPROVEN; no sampled tokens survive parent watchdog timeout. Suppressing reasoning may not fix prefill/runtime.','gpu_hours_used':0.36256916666666505,'gpu_hours_original_cap':0.75,'remaining_gpu_hours':0.75-0.36256916666666505,'quality_measured':False,'no_weight_download':True}
dest.write_text(json.dumps(report,indent=2)+'\n');(out/'template-no-thinking.jinja').write_text(fixed)
print(json.dumps(report))
