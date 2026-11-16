import hashlib,json,sys,time
from pathlib import Path
sys.path[:0]=['scripts','src']
from v20_train_core import render_trajectory
from transformers import AutoTokenizer
from lifemate.run_io import atomic_json
root=Path('outputs/handoff/v20/g3-candidate-01')
assert not (root/'report.json').exists()
manifest=json.loads((root/'manifest.json').read_text())
assert hashlib.sha256((root/'messages.jsonl').read_bytes()).hexdigest()==manifest['messages_sha256']
rows=[json.loads(l) for l in (root/'messages.jsonl').read_text().splitlines()]
report={'sources':len(rows),'templates':{},'g3_frozen':False,'launch_authorized':False,'masking_fraction':manifest['masked_fraction']}
for arm,path in [('G0-A','models/hf-qwen3.5-4b'),('G0-B','outputs/handoff/v20/qwen3-tokenizer')]:
 tokenizer=AutoTokenizer.from_pretrained(path,local_files_only=True)
 tokens=supervised=maximum=0;failures=[];rendered=0;started=time.monotonic()
 with (root/(arm+'-lengths.jsonl')).open('x') as stream:
  for row in rows:
   try:
    record=render_trajectory(row['messages'],row['tools'],tokenizer)
    length=len(record['input_ids']);target=sum(t!=-100 for t in record['labels'])
    stream.write(json.dumps({'id':row['id'],'tokens':length,'supervised':target})+'\n')
    tokens+=length;supervised+=target;maximum=max(maximum,length);rendered+=1
   except ValueError as error:failures.append({'id':row['id'],'error':str(error)})
 report['templates'][arm]={'rendered':rendered,'tokens':tokens,'max_tokens':maximum,'supervised_tokens':supervised,'failures':failures,'render_seconds':time.monotonic()-started,'chat_template_sha256':hashlib.sha256(tokenizer.chat_template.encode()).hexdigest(),'minimum_tokens_per_second_2epochs_11h':2*tokens/(11*3600),'minimum_tokens_per_second_3epochs_11h':3*tokens/(11*3600)}
 atomic_json(root/'render-progress.json',report)
 print(json.dumps({'arm':arm,'rendered':rendered,'tokens':tokens,'failures':len(failures)}),flush=True)
report['render_pass']=all(t['rendered']==len(rows) and not t['failures'] for t in report['templates'].values())
report['projection_note']='Necessary amortized rates,excluding evaluation and setup;no base chosen or measured B throughput.'
atomic_json(root/'report.json',report)
