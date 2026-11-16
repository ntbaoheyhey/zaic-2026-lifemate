import json, sys
from pathlib import Path
sys.path.insert(0, 'scripts')
import c_synth_intake as c
from synthlib import replay
batch=sys.argv[1]; start=int(sys.argv[2]); end=int(sys.argv[3])
rows=c.load_rows(c.SYNTH/'staged'/batch/'audit-20.jsonl')
for i,r in list(enumerate(rows))[start:end]:
 env,before,results=replay(r); after=env.get_state()
 changed={k:{'before':before.get(k),'after':v} for k,v in after.items() if before.get(k)!=v}
 shown={'id':r['id'],'app':r['meta']['app'],'family':r['meta']['family'],'text':r['audio_text'],'noisy':r.get('audio_text_asr'), 'time':r['context'].get('current_time'),'history':r['history'],'initial':{k:v for k,v in r['environment'].items() if k!='_meta'},'calls':r['label']['tool_calls'],'results':results,'state_changes':changed}
 print(i+1,r['id']); print(json.dumps(shown,ensure_ascii=False).replace(r['id'],'@'))
