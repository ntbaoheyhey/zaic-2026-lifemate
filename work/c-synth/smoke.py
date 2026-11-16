import sys,json,collections,traceback
sys.path.insert(0,'scripts')
import c_synth_scenarios as s
from c_synth_intake import PACK
from synthlib import CATALOG
from validate_synth import worker
b=s.banks_at('work/c-synth/banks'); t=s.blueprints(CATALOG);errors=[];rows=[]
for i in range(330):
 app=s.APPS[i%11];f=list(s.FAMILIES)[(i//11)%9]
 if f=='date_time':app=s.DATE_APPS[i%4]
 try:
  r=s.make_row(CATALOG,b,app,f,f'syn-c-c01-{i:06d}',1000000+i,t)
  res=worker((r,'teammate'));rows.append(r)
  if not res['pass']:errors.append((i,app,f,res))
 except Exception as e:errors.append((i,app,f,str(e)));traceback.print_exc(limit=2)
print('errors',len(errors),errors[:30])
open('work/c-synth/smoke.jsonl','w').write(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
for r in rows[:12]:print(r['id'],r['meta']['family'],r['audio_text'],r['label']['tool_calls'])
