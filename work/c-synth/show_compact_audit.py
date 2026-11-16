import sys,json
sys.path.insert(0,'scripts')
import c_synth_intake as c
from synthlib import replay
batch,start,end=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
rows=c.load_rows(c.SYNTH/'staged'/batch/'audit-20.jsonl')
for i,r in list(enumerate(rows))[start:end]:
    env,before,results=replay(r)
    after=env.get_state()
    changed={app:{k:v for k,v in state.items() if before.get(app,{}).get(k)!=v} for app,state in after.items() if app!='_meta' and before.get(app)!=state}
    shown={'id':r['id'],'app':r['meta']['app'],'family':r['meta']['family'],'text':r['audio_text'],'noisy':r.get('audio_text_asr'),'time':r['context']['current_time'],'installed_apps':list(r['context']['installed_apps']),'history':r['history'],'initial':{k:v for k,v in r['environment'].items() if k!='_meta'},'calls':r['label']['tool_calls'],'results':results,'changed_fields':changed}
    print(i+1,json.dumps(shown,ensure_ascii=False).replace(r['id'],'@'))
