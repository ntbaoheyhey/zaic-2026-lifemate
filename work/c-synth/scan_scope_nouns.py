"""Review only delivered C noisy rows for meaning-bearing scope changes."""
import json,re,sys
from collections import Counter
sys.path.insert(0,'scripts')
import c_synth_intake as c
bus=json.loads((c.BASE/'C2A.json').read_text())
excluded=set(bus.get('synth_quality_exclusions',{}).get('row_ids',[]))
feedback=json.loads((c.BASE/'A2C.json').read_text()).get('synth_feedback',[])
rejected={x['batch'] for x in feedback if x.get('status')=='REJECTED' and x.get('batch')}
terms=('loại','khẩu','phần','bếp');flags=[];checked=0;pins={}
for entry in bus['synth_batches']:
 if entry['source']!='C' or entry['batch'] in rejected:continue
 p=c.ROOT/entry['path'];assert c.sha(p)==entry['sha256'];pins[entry['batch']]=entry['sha256']
 with p.open() as stream:
  for line in stream:
   r=json.loads(line)
   if r['view']!='noisy' or r['id'] in excluded:continue
   checked+=1;v=r['validation_row'];deltas=[]
   for i,t in enumerate([v]+[t for t in v.get('history',[]) if t['role']=='user']):
    clean=t['audio_text'];noisy=t.get('audio_text_asr',clean)
    a=Counter(re.findall(r'\w+',clean.casefold()));b=Counter(re.findall(r'\w+',noisy.casefold()))
    delta={w:[a[w],b[w]] for w in terms if a[w]!=b[w]}
    if delta:deltas.append({'turn':i,'delta':delta,'clean':clean,'noisy':noisy})
   if deltas:flags.append({'id':r['id'],'batch':entry['batch'],'app':v['meta']['app'],'family':v['meta']['family'],'changes':deltas,'calls':v['label']['tool_calls']})
report={'time':c.now(),'checked_eligible_noisy':checked,'flagged':len(flags),'per_app':dict(Counter(r['app'] for r in flags)),'per_batch':dict(Counter(r['batch'] for r in flags)),'terms':terms,'rows':flags,'input_pins':pins,'input_policy':'Delivered C synthetic rows and A intake verdicts only; no evaluation input.'}
c.save(c.BASE/'C/c13-scope-noun-review.json',report)
print(json.dumps({k:v for k,v in report.items() if k not in ('rows','input_pins')},ensure_ascii=False))
for r in flags[:8]:print(json.dumps(r,ensure_ascii=False))
