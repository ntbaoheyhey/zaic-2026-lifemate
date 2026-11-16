import json,sys,datetime,hashlib
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path[:0]=['scripts','src']
from transformers import AutoTokenizer
from v20_train_core import render_trajectory
from v20_g0_cuda import exact_action
from lifemate.native_agent import native_protocol
from lifemate.data import tools_from_catalog
root=Path('.');out=root/'work/v206-initiatives';now=lambda:datetime.datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
catalog=tools_from_catalog(Path('/Users/bao/Downloads/train+public_test'),'train')
results={}
for arm,model in [('G0-A','models/hf-qwen3.5-4b'),('G0-B','outputs/handoff/v20/qwen3-tokenizer')]:
 rows=[json.loads(l) for l in (root/f'outputs/handoff/v20/g0-data-03/{arm}.jsonl').read_text().splitlines()]
 hist=current=hs=cs=0
 for row in rows:
  labels=list(row['labels']);original=list(labels)
  for span in row['spans']:
   a,b=span['start'],span['end']
   if span['message_index']<row['first_current_message']:
    hist+=b-a;hs+=1;labels[a:b]=[-100]*(b-a)
   else:
    current+=b-a;cs+=1;assert labels[a:b]==original[a:b]
  assert sum(x!=-100 for x in labels)==sum(s['end']-s['start'] for s in row['spans'] if s['message_index']>=row['first_current_message'])
 results[arm]={'sources':len(rows),'historical_tokens':hist,'current_tokens':current,'historical_spans':hs,'current_spans':cs,'removed_supervision_fraction':hist/(hist+current),'all_current_labels_preserved':True,'all_context_tokens_unchanged':True,'cpu_pass':hist/(hist+current)>=.2}
print('I01',json.dumps(results),flush=True)
(out/'i01-objective.json').write_text(json.dumps({'time':now(),'results':results,'gpu_hours':0,'quality_measured':False},indent=2)+'\n')
compacted={}
for arm,model in [('G0-A','models/hf-qwen3.5-4b'),('G0-B','outputs/handoff/v20/qwen3-tokenizer')]:
 rows=[json.loads(l) for l in (root/f'outputs/handoff/v20/g0-data-03/{arm}.jsonl').read_text().splitlines()]
 tokenizer=AutoTokenizer.from_pretrained(root/model,local_files_only=True)
 original=tokenizer.chat_template
 protocol=native_protocol(original)
 tokenizer.chat_template=original.replace('| tojson',"| tojson(separators=(',', ':'))")
 totals={'before_tokens':0,'after_tokens':0,'schemas_equal':0,'targets_equal':0,'sources':len(rows)}
 for row in rows:
  new=render_trajectory(row['messages'],row['tools'],tokenizer)
  oldtools=row['text'].split('<tools>\n',1)[1].split('\n</tools>',1)[0]
  newtools=new['text'].split('<tools>\n',1)[1].split('\n</tools>',1)[0]
  assert [json.loads(s) for s in oldtools.splitlines()]==[json.loads(s) for s in newtools.splitlines()]==row['tools']
  totals['schemas_equal']+=1
  assert len(row['spans'])==len(new['spans'])
  for a,b in zip(row['spans'],new['spans'],strict=True):
   before=tokenizer.decode(row['input_ids'][a['start']:a['end']]);after=tokenizer.decode(new['input_ids'][b['start']:b['end']])
   assert a['message_index']==b['message_index']
   assert before==after or exact_action(after,before,catalog,protocol)
   totals['targets_equal']+=1
  totals['before_tokens']+=len(row['input_ids']);totals['after_tokens']+=len(new['input_ids'])
 totals['token_reduction']=1-totals['after_tokens']/totals['before_tokens'];totals['cpu_pass']=totals['token_reduction']>=.1
 totals['template_sha256']=hashlib.sha256(tokenizer.chat_template.encode()).hexdigest();compacted[arm]=totals
 print('I03',arm,json.dumps(totals),flush=True)
(out/'i03-compaction.json').write_text(json.dumps({'time':now(),'results':compacted,'gpu_hours':0,'quality_measured':False},indent=2)+'\n')
