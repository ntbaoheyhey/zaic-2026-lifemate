import json
from collections import Counter,defaultdict
from pathlib import Path
source=Path('outputs/handoff/v22/synth/accepted/c10-sources.jsonl')
pairs=defaultdict(list)
for line in source.open():
 r=json.loads(line)
 if r['meta'].get('contrast_group'):
  pairs[r['meta']['contrast_group']].append(r)
stats=Counter()
examples=[]
for rows in pairs.values():
 if len(rows)!=2:
  stats['unpaired']+=1
  continue
 a=next((r for r in rows if r['meta']['family']=='ask'),None)
 if a:
  other=next(r for r in rows if r is not a)
  ask=a['label']['tool_calls'][0]['arguments']
  match=any(c['name']==ask['tool_name'] for c in other['label']['tool_calls'])
  stats['ask_same_tool' if match else 'ask_different_tool']+=1
  if not match and len(examples)<2:
   examples.append({'ask':ask,'other_calls':other['label']['tool_calls']})
 else:
  stats['history_pair']+=1
print(dict(stats))
print(examples)
