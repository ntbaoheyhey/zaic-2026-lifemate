import hashlib,json,sys
from pathlib import Path
from datetime import datetime
repo=Path.cwd();code=repo/'.worktrees/train';sys.path[:0]=[str(code/'scripts'),str(code/'src')]
from transformers import AutoTokenizer
from v2010_preference import render_pair
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
base=repo/'work/v2010-i17';out=base/'objective-data.json'
assert not out.exists()
verdict=json.loads((base/'audit-verdict.json').read_text())
assert verdict['status']=='PASS_DATA_ELIGIBILITY' and sha(base/'pairs.jsonl')==verdict['pairs_sha256']
tok=AutoTokenizer.from_pretrained(repo/'outputs/handoff/v20/qwen3-tokenizer',local_files_only=True)
pairs=[json.loads(l) for l in (base/'pairs.jsonl').read_text().splitlines()]
rows=[render_pair(p,tok) for p in pairs]
path=base/'tokenized-pairs.jsonl'
with path.open('x') as f:
 for row in rows:f.write(json.dumps(row)+'\n')
counts={s:{'all_assistant':sum(sum(x!=-100 for x in r[s]['labels']) for r in rows),'current_assistant':sum(sum(r[s]['current_mask']) for r in rows),'tokens':sum(len(r[s]['input_ids']) for r in rows)} for s in ('chosen','rejected')}
eos=tok.convert_tokens_to_ids('<|im_end|>')
for r in rows:
 for side in ('chosen','rejected'):
  v=r[side]
  assert all(v['labels'][p['end']-1]==eos for p in v['spans'])
  assert len(v['current_mask'])==sum(x!=-100 for x in v['labels'])
report={'time':datetime.now().astimezone().isoformat(),'pairs':len(rows),'parents':len({r['parent_id'] for r in rows}),'max_tokens':max(len(r['input_ids']) for r in rows),'counts':counts,'all_assistant_eos_supervised':True,'observations_and_history_excluded_from_preference':True,'history_retained_in_positive_sft':True,'pair_sha256':sha(base/'pairs.jsonl'),'data_verdict_sha256':sha(base/'audit-verdict.json'),'tokenized_sha256':sha(path),'template_sha256':hashlib.sha256(tok.chat_template.encode()).hexdigest(),'gpu_launch':False}
out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
