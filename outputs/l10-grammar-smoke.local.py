import json,time,statistics,hashlib
from pathlib import Path
from transformers import AutoTokenizer
from lmformatenforcer import JsonSchemaParser,TokenEnforcer,TokenEnforcerTokenizerData
out=Path('outputs/l10-grammar-smoke-01.json')
assert not out.exists()
start=time.perf_counter()
tok=AutoTokenizer.from_pretrained('models/qwen3.5-4b-4bit',local_files_only=True)
zero=tok.encode('0',add_special_tokens=False)[-1]
special=set(tok.all_special_ids)
regular=[]
for i in range(len(tok)):
 if i in special: continue
 after=tok.decode([zero,i])[1:]; single=tok.decode([i])
 regular.append((i,after,len(after)>len(single)))
data=TokenEnforcerTokenizerData(regular,lambda ids:tok.decode(ids).rstrip('�'),tok.eos_token_id,False,len(tok))
setup=time.perf_counter()-start
schema={'type':'object','properties':{'action':{'enum':['call','finish']},'name':{'enum':['alarm.create']},'arguments':{'type':'object','properties':{'time':{'type':'string'},'label':{'type':'string'}},'required':['time'],'additionalProperties':False}},'required':['action'],'additionalProperties':False}
cases=[
 ('valid_call','{"action":"call","name":"alarm.create","arguments":{"time":"07:00","label":"Thức dậy"}}',True),
 ('valid_empty','{"action":"finish"}',True),
 ('unknown_tool','{"action":"call","name":"alarm.delete","arguments":{"time":"07:00"}}',False),
 ('wrong_type','{"action":"call","name":"alarm.create","arguments":{"time":7}}',False),
 ('extra_key','{"action":"finish","secret":true}',False),
 ('text_answer','Tôi đã đặt báo thức.',False),
 ('semantic_bad_time','{"action":"call","name":"alarm.create","arguments":{"time":"99:99"}}',True)]
results=[];times=[]
for name,text,expect in cases:
 e=TokenEnforcer(data,JsonSchemaParser(schema));seq=[];accepted=True;blocked=None
 for i,tid in enumerate(tok.encode(text,add_special_tokens=False)):
  t=time.perf_counter();allowed=e.get_allowed_tokens(seq).allowed_tokens;times.append(time.perf_counter()-t)
  if tid not in allowed:accepted=False;blocked=i;break
  seq.append(tid)
 can_end=tok.eos_token_id in e.get_allowed_tokens(seq).allowed_tokens if accepted else False
 accepted=accepted and can_end
 results.append({'case':name,'expected_accept':expect,'accepted':accepted,'first_blocked_token':blocked})
d={'id':'l10-grammar-smoke-01','kind':'CPU tokenizer mask contract, no model generation or T4 latency','package':'lm-format-enforcer==0.11.3','tokenizer':'Qwen3.5-4B local pinned','vocab_size':len(tok),'setup_seconds':setup,'mask_calls':len(times),'mask_ms_median':statistics.median(times)*1000,'mask_ms_p95':sorted(times)[int(.95*(len(times)-1))]*1000,'cases':results,'passed':all(x['accepted']==x['expected_accept'] for x in results),'limitations':['Not XML tool parser integration','Schema does not validate time semantics; env.validate still required','No transformers.generate/T4 measurement; cannot predict end-to-end overhead'],'schema':schema}
out.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in d.items() if k!='schema'},ensure_ascii=False,indent=2))
