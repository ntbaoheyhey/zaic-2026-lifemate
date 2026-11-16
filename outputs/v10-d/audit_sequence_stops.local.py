import json,sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,'src')
from lifemate.run_io import atomic_json
base=Path('outputs/v10-d');output=base/'sequence-stop-audit-01.json'
assert not output.exists()
read=lambda p:[json.loads(line) for line in p.read_text().splitlines()]
traces=read(base/'main-oracle-sequence-03.traces.jsonl')
preds={r['id']:r for r in read(base/'main-oracle-sequence-03.jsonl')}
error_counts=Counter();failed_stops=Counter();text_kinds=Counter();ids=set();zero_ids=set();failed=[]
for t in traces:
 names=t['oracle_name_sequence'];actual=[c['name'] for c in preds[t['id']]['tool_calls']]
 assert actual==names[:len(actual)]
 if actual!=names:
  failed.append(t['id']);failed_stops[t['stop_reason']]+=1
 for e in t['oracle_interventions']:
  if 'parse_error' not in e:continue
  error_counts[e['parse_error']]+=1;ids.add(t['id'])
  text_kinds['empty_string' if e['raw_model_output']=='' else 'whitespace_only' if not e['raw_model_output'].strip() else 'nonempty_text']+=1
  if e['executed_before']==0:zero_ids.add(t['id'])
audit={'samples':len(traces),'all_actual_name_sequences_are_gold_prefix':True,'exact_sequence':152-len(failed),'incomplete_sequence':len(failed),'incomplete_stop_reasons':dict(failed_stops),'oracle_error_counts':dict(error_counts),'oracle_error_raw_output_kinds':dict(text_kinds),'samples_with_oracle_error':len(ids),'samples_with_oracle_error_before_first_call':len(zero_ids),'incomplete_ids':failed,'files':['outputs/v10-d/main-oracle-sequence-03.traces.jsonl','outputs/v10-d/main-oracle-sequence-03.jsonl'],'caveat':'Read-only analysis; no intervention on EOS, training, or controller. No-argument proposal is not itself a malformed schema. Existing oracle wraps it into format-repair input.'}
atomic_json(output,audit)
print(json.dumps({k:v for k,v in audit.items() if not k.endswith('_ids')},ensure_ascii=False))
