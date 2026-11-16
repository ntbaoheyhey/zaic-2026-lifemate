import sys,json
sys.path.insert(0,'scripts')
import c_synth_intake as c
from synthlib import replay
rows=c.load_rows(sys.argv[1]);start,end=int(sys.argv[2]),int(sys.argv[3])
for i,r in list(enumerate(rows))[start:end]:
 env,before,results=replay(r);after=env.get_state()
 active=set([r['meta']['app']]+[a['name'].split('.')[0] for a in r['label']['tool_calls']])
 changed={app:{k:v for k,v in state.items() if before.get(app,{}).get(k)!=v} for app,state in after.items() if app!='_meta' and before.get(app)!=state}
 shown={'id':r['id'],'app':r['meta']['app'],'family':r['meta']['family'],'text':r['audio_text'],'noisy':r.get('audio_text_asr'),'time':r['context']['current_time'],'history':r['history'],'initial':{k:v for k,v in r['environment'].items() if k in active},'calls':r['label']['tool_calls'],'effects':changed}
 print(i+1,json.dumps(shown,ensure_ascii=False).replace(r['id'],'@'))
