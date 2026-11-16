import json,sys
from pathlib import Path
sys.path.insert(0,'scripts')
import c_synth_intake as c
from synthlib import replay
name=sys.argv[1]; start=int(sys.argv[2]) if len(sys.argv)>2 else 0; count=int(sys.argv[3]) if len(sys.argv)>3 else 10
rows=c.load_rows(c.SYNTH/'staged'/name/'audit-20.jsonl')
for n,row in enumerate(rows[start:start+count],start+1):
 env,before,_=replay(row)
 after=env.get_state()
 changed={app:{'before':before.get(app),'after':after.get(app)} for app in set(before)|set(after) if before.get(app)!=after.get(app)}
 print(json.dumps({'n':n,'id':row['id'],'app':row['meta']['app'],'family':row['meta']['family'],'time':row['context']['current_time'],'text':row['audio_text'],'noisy':row.get('audio_text_asr'),'history':row['history'],'label':row['label'],'changed':changed,'read_uses':row['meta'].get('read_uses')},ensure_ascii=False))
