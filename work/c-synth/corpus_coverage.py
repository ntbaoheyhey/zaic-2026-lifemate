"""Stream delivered C rows for coverage; never read evaluation data."""
import json,sys
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,'scripts')
import c_synth_intake as c
from synthlib import SPECS
bus=json.loads((c.BASE/'C2A.json').read_text())
feedback=json.loads((c.BASE/'A2C.json').read_text()).get('synth_feedback',[])
rejected={r['batch'] for r in feedback if r.get('status')=='REJECTED' and r.get('batch')}
exclude=set(bus.get('synth_quality_exclusions',{}).get('row_ids',[]))
apps=Counter();families=Counter();tools=Counter();by_view=Counter();by_source=Counter();tool_families=defaultdict(Counter);missing=defaultdict(Counter);excluded=Counter();batches=[];gross=0;clean=0
for entry in bus['synth_batches']:
 if entry['source']!='C' or entry['batch'] in rejected:continue
 path=c.ROOT/entry['path'];assert c.sha(path)==entry['sha256']
 count=0;usable=0
 with path.open() as stream:
  for line in stream:
   row=json.loads(line);count+=1
   if row['id'] in exclude:excluded[entry['batch']]+=1;continue
   usable+=1;by_view[row['view']]+=1;by_source[row.get('source',row['validation_row']['meta'].get('source','unknown'))]+=1
   if row['view']!='clean':continue
   clean+=1;v=row['validation_row'];app=v['meta']['app'];family=v['meta']['family'];apps[app]+=1;families[family]+=1
   for action in v['label']['tool_calls']:
    if action['name'].split('.')[0] in c.NEW_APPS:
     tools[action['name']]+=1;tool_families[action['name']][family]+=1
    if action['name']=='sys.ask_missing_info':
     for slot in action['arguments']['params']:missing[action['arguments']['tool_name']][slot]+=1
 assert count==entry['rows'];gross+=count;batches.append({'batch':entry['batch'],'gross_rows':count,'usable_rows':usable,'sha256':entry['sha256']})
newtools=sorted(t for t in SPECS if t.split('.')[0] in c.NEW_APPS)
report={'time':c.now(),'source':'C','delivered_batches':len(batches),'rejected_batches':sorted(rejected),'gross_training_rows':gross,'applicable_quality_exclusions':dict(excluded),'excluded_rows':sum(excluded.values()),'eligible_rows':sum(by_view.values()),'view_counts':dict(by_view),'source_counts':dict(by_source),'clean_rows':clean,'clean_per_app':dict(apps),'clean_family_counts':dict(families),'clean_family_percent':{f:round(100*n/clean,3) for f,n in families.items()},'new_app_tool_count':len(newtools),'tool_counts':{t:tools[t] for t in newtools},'tool_families':{t:dict(tool_families[t]) for t in newtools},'missing_slots':{t:dict(v) for t,v in missing.items()},'batches':batches,'all_input_sha256_pass':True,'input_policy':'Delivered C synthetic rows, A intake verdicts and schema only; no test or analysis inputs.'}
tag=sys.argv[1] if len(sys.argv)>1 else 'latest'
c.save(c.BASE/'C'/f'c13-{tag}-corpus-coverage.json',report)
print(json.dumps({k:report[k] for k in ('delivered_batches','gross_training_rows','excluded_rows','eligible_rows','view_counts','clean_family_percent','new_app_tool_count')},ensure_ascii=False))
print('least_covered_tools',sorted(report['tool_counts'].items(),key=lambda x:x[1])[:12])
print('missing_slots',report['missing_slots'])
