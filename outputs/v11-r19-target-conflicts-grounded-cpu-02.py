"""Exact prompt-target consistency diagnostic; does not modify training data."""
import collections
import hashlib
import json
from pathlib import Path
from lifemate.run_io import atomic_json,timestamp
from r11_rationalize import digest

groups=collections.defaultdict(list)
hashes={}
counts={}
for arm in ('main','r4'):
 folder=Path('outputs/v11-r5-render-main-e5-01' if arm=='main' else 'outputs/v11-r5-render-r4-grounded-e5-02')
 reportpath=folder/'report.json'
 path=folder/'train-ready.jsonl'
 report=json.loads(reportpath.read_text())
 assert report['files_sha256'][str(path)]==digest(path)
 hashes.update({str(p):digest(p) for p in [path,reportpath]})
 rows=[json.loads(line) for line in path.read_text().splitlines()]
 assert len(rows)==report['pairs']
 counts[arm]=len(rows)
 for row in rows:
  assert row['terminal']==(row['completion']=='<|im_end|>\n')
  assert row['source_id'] not in row['demonstration_sources']
  key=hashlib.sha256(row['prompt'].encode()).hexdigest()
  groups[key].append((arm,row))
conflicts=[]
duplicates=0
for key,group in groups.items():
 if len(group)<2:continue
 assert len({row['prompt'] for _,row in group})==1
 targets={row['completion'] for _,row in group}
 terminal={row['terminal'] for _,row in group}
 duplicates+=len(group)-len(targets)
 if len(targets)>1:
  conflicts.append({'prompt_sha256':key,'terminal_continuation_conflict':len(terminal)>1,'rows':[{'arm':arm,'id':r['id'],'source_id':r['source_id'],'terminal':r['terminal'],'completion_sha256':hashlib.sha256(r['completion'].encode()).hexdigest()} for arm,r in group]})
out=Path('outputs/v11-r19-target-conflicts-grounded-cpu-02.json')
assert not out.exists()
report={'time':timestamp(),'pairs_by_arm':counts,'unique_prompt_groups':len(groups),'identical_prompt_target_repeats':duplicates,'multiple_target_prompt_groups':len(conflicts),'terminal_continuation_conflict_groups':sum(r['terminal_continuation_conflict'] for r in conflicts),'conflicts':conflicts,'input_sha256':hashes,'scope':'Exact text equality only; does not detect semantic contradictions between different prompts. No data/recipe changes.'}
atomic_json(out,report)
print(json.dumps({k:v for k,v in report.items() if k not in ['conflicts','input_sha256']}))
