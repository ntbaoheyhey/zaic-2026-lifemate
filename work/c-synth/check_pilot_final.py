import sys,json,random,hashlib
from pathlib import Path
sys.path.insert(0,'scripts')
import c_synth_intake as i
p=Path('work/c-synth/pilot-300-final')
rows=i.load_rows(p/'sources.jsonl')
filtered,rejects=i.filter_candidates(rows,[],i.local_forbidden(),i.reference_texts(),i.reference_scenarios())
i.write_rows(p/'candidates.jsonl',filtered)
selected=random.Random(i.sha(p/'candidates.jsonl')).sample(filtered,20)
i.write_rows(p/'audit-20.jsonl',selected)
i.save(p/'intake-check.json',{'accepted':len(filtered),'rejected':rejects,'leak_check':'pass','candidates_sha256':i.sha(p/'candidates.jsonl')})
for r in selected:
 print(r['id'],r['meta']['app'],r['meta']['family'],r['context']['current_time'],'\nTEXT:',r['audio_text'],'\nNOISY:',r.get('audio_text_asr'))
 print('HISTORY:',json.dumps(r['history'],ensure_ascii=False));print('STATE:',json.dumps({k:v for k,v in r['environment'].items() if k!='_meta'},ensure_ascii=False));print('CALLS:',json.dumps(r['label']['tool_calls'],ensure_ascii=False))
print('accepted',len(filtered),'rejects',rejects)
