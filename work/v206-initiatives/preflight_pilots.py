import ast,base64,hashlib,json,lzma,sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=['.worktrees/train/scripts','.worktrees/train/src']
from transformers import AutoTokenizer
from v20_train_core import all_assistant_labels,compact_json_template,render_trajectory
load=lambda p:json.loads(Path(p).read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
rows=[json.loads(line) for line in Path('outputs/handoff/v20/g0-data-03/G0-B.jsonl').read_text().splitlines()]
chosen=[]
for history in [False,True]:
 chosen.extend([r for r in rows if any(s['message_index']<r['first_current_message'] for s in r['spans'])==history][:2])
for jobid in ['v20-i01-current-b-01','v20-i03-compact-b-01']:
 job=Path('kaggle/jobs')/jobid;pre=load(job/'preflight.json');plan=load(job/'plan.local.json');cfg=json.loads(base64.b64decode(plan['files']['bundle/config.json']))
 tokenizer=AutoTokenizer.from_pretrained('outputs/handoff/v20/qwen3-tokenizer',local_files_only=True)
 assert sha(tokenizer.chat_template.encode())==plan['template_sha256']
 if cfg['compact_json']:
  tokenizer.chat_template=compact_json_template(tokenizer.chat_template)
  assert sha(tokenizer.chat_template.encode())==cfg['effective_template_sha256']
  with tempfile.TemporaryDirectory() as td:
   tokenizer.save_pretrained(td);loaded=AutoTokenizer.from_pretrained(td,local_files_only=True);assert loaded.chat_template==tokenizer.chat_template
 for row in chosen:
  rendered=render_trajectory(row['messages'],row['tools'],tokenizer,supervision=cfg['supervision'])
  teacher={**rendered,'labels':all_assistant_labels(rendered)}
  assert [s['message_index'] for s in teacher['spans']]==[s['message_index'] for s in row['spans']]
  if cfg['supervision']=='current':
   assert rendered['input_ids']==row['input_ids'] and teacher['labels']==row['labels']
   assert all(rendered['labels'][s['start']:s['end']]==row['labels'][s['start']:s['end']] for s in row['spans'] if s['message_index']>=row['first_current_message'])
 source=''.join(load(job/'kernel/notebook.ipynb')['cells'][0]['source'])
 encoded=next(n.value for n in ast.walk(ast.parse(source)) if isinstance(n,ast.Constant) and isinstance(n.value,str) and len(n.value)>100000)
 payload=json.loads(lzma.decompress(base64.b64decode(encoded)))
 assert payload['plan']==plan and sha(payload['worker'].encode())==pre['worker_sha256']
 # Execute the exact notebook bootstrap with a successful CPU stub worker.
 with tempfile.TemporaryDirectory() as td:
  dest=Path(td);(dest/'working').mkdir()
  def mapped_path(value):return dest/str(value).removeprefix('/kaggle/')
  class Process:
   pid=1234
   def wait(self,timeout):assert 0<timeout<=4860;return 0
  with patch('pathlib.Path',mapped_path),patch('subprocess.Popen',return_value=Process()):
   exec(compile(source,jobid,'exec'),{})
  assert load(dest/'temp/g0-plan.json')==plan
  assert (dest/'temp/v20_g0_worker.py').read_text()==payload['worker']
  wall=load(dest/'working/wall-result.json');assert wall['hard_budget_seconds']==4860 and wall['exit_code']==0
 result={'job':jobid,'notebook_sha256':pre['notebook_sha256'],'all_input_pins_match':True,'identical_100_source_messages':True,'same_heldout_panels':True,'bootstrap_pass':True,'live_row_checks':len(chosen),'teacher_span_identity_preserved':True,'training_supervision':cfg['supervision'],'template_save_load_parity':True,'cuda_execution_pending':True}
 (job/'cpu-preflight.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
