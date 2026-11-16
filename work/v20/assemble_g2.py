import collections,datetime,hashlib,json
from pathlib import Path
out=Path('outputs/handoff/v20/g2-manifest-01')
assert not (out/'report.json').exists()
sha=lambda p:hashlib.file_digest(Path(p).open('rb'),'sha256').hexdigest()
read=lambda p:json.loads(Path(p).read_text())
part_path=Path('outputs/handoff/v19/u11-fam120-v193-01/family-partition.json')
blocked=set(read(part_path)['heldout_families'])
source_specs=[('outputs/handoff/v19/u2-pilot50-v192b-03','public'),('outputs/handoff/v19/u2-scale1900-v192b-01','public'),('outputs/handoff/v20/g2-train45-b01-fixed','train'),('outputs/handoff/v20/g2-unseen11-b02-fixed','public'),('outputs/handoff/v20/g2-train45-b03','train'),('outputs/handoff/v20/g2-train45-b04','train')]
tasks=[];sources=[];excluded=[];duplicates=[];seen={};ids=set()
for name,runtime in source_specs:
 p=Path(name);r=read(p/'report.json');rows=read(p/'tasks.json')
 assert r['manual_audit_pass']>=18 and len(rows)==r['tasks']==r['execution_pass']
 assert sha(p/'tasks.json')==r['tasks_sha256']
 assert len({t['id'] for t in rows})==len(rows)
 kept=0
 for t in rows:
  family=set(t['template_id'].split('+'))
  if family&blocked:
   excluded.append({'id':t['id'],'source':name,'reason':'frozen_heldout_primitive','families':sorted(family&blocked)});continue
  assert t['id'] not in ids
  content={k:t[k] for k in ['visible_input','initial_state','reference_calls']}
  key=hashlib.sha256(json.dumps(content,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
  if key in seen:
   duplicates.append({'id':t['id'],'duplicate_of':seen[key]});continue
  seen[key]=t['id'];ids.add(t['id']);kept+=1
  tasks.append({**t,'source_batch':name,'runtime_panel':runtime,'catalog_path':str(p/'catalog.json'),'training_eligible':True})
 sources.append({'path':name,'tasks':len(rows),'retained':kept,'runtime_panel':runtime,'tasks_sha256':sha(p/'tasks.json'),'report_sha256':sha(p/'report.json'),'catalog_sha256':sha(p/'catalog.json'),'manual_audit':r['manual_audit_pass']})
(out/'tasks.json').write_text(json.dumps(tasks,ensure_ascii=False)+'\n')
(out/'excluded.json').write_text(json.dumps(excluded,indent=2)+'\n')
(out/'duplicates.json').write_text(json.dumps(duplicates,indent=2)+'\n')
apps=collections.Counter(a for t in tasks for a in t.get('source_apps',[t['app']]))
report={'time':datetime.datetime.now().astimezone().isoformat(),'stage':'G2-a provisional assembly; G2-b/c not completed','tasks':len(tasks),'apps':dict(apps),'sources':sources,'heldout_primitive_exclusions':len(excluded),'heldout_family_collisions':0,'exact_duplicates_removed':len(duplicates),'task_ids_unique':True,'task_file_sha256':sha(out/'tasks.json'),'family_partition_sha256':sha(part_path),'legacy_U1_44':'Not included: separate reaudit reports35 usable and tasks lack registered primitive-family labels; no new audit or mutation.','G2_count_range_met':5000<=len(tasks)<=10000,'final_G3_frozen':False,'training_eligible':True}
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['tasks','heldout_primitive_exclusions','heldout_family_collisions','exact_duplicates_removed','G2_count_range_met','final_G3_frozen']}))
