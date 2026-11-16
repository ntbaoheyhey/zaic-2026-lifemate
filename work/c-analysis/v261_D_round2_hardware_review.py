import fcntl,hashlib,json,os,re,tempfile
from datetime import datetime,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
M=Path('/Users/bao/Documents/ChatGPT/zaic');H=M/'outputs/handoff/v22'
load=lambda p:json.loads(p.read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
n=load(H/'D2C.json')['v261_round2_hardware'];assert sha(M/n['receipt'])==n['receipt_sha256']
r=load(M/n['receipt']);rows=[]
for row in r['jobs']:
 p=M/row['receipt'];assert sha(p)==row['receipt_sha256'];record=load(p);meta=record['metadata'];L=p.parent
 plan=load(L/'plan.local.json');pre=load(L/'cpu-preflight.json');local=load(L/'kernel/kernel-metadata.json');privacy=load(L/'privacy.json')
 assert sha(L/'plan.local.json')==row['plan_sha256']==pre['plan_sha256']
 assert plan['job']==record['job']==row['job']
 assert record['notebook_version']==meta['currentVersionNumber']==row['notebook_version']==1
 assert meta['machineShape']==row['machine_shape']=='NvidiaTeslaT4'
 assert meta['isPrivate'] and record['private'] and privacy['private'] and privacy['group_editor_verified']
 assert local['id']==meta['ref']==record['kernel_ref']
 norm=lambda xs:sorted(re.sub(r'/[0-9]+$','',x) for x in xs)
 assert norm(local['dataset_sources'])==norm(meta['datasetDataSources'])
 assert norm(local['kernel_sources'])==norm(meta['kernelDataSources'])
 assert not meta['competitionDataSources'] and not meta['modelDataSources']
 rows.append({'job':row['job'],'plan_sha256':row['plan_sha256'],'metadata_receipt_sha256':sha(p),'notebook_version':1,'hardware':'NvidiaTeslaT4','private':True,'attachments_match':True})
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'));deadline=datetime.fromisoformat(n['time'])+timedelta(minutes=15)
report={'time':now.isoformat(),'status':'PASS_SEVEN_RETAINED_T4_VERSION1_ATTACHMENTS','notice_time':n['time'],'deadline':deadline.isoformat(),'within_deadline':now<=deadline,'source_receipt':n['receipt'],'source_receipt_sha256':n['receipt_sha256'],'rows':rows,'scope':'Independent hash, version, privacy, hardware and exact sealed-attachment binding of retained metadata. No new remote read, inference, collection status, timing result, public delivery or final-flags approval inferred. Bind completed outputs to the same launch before using T4 counters.','auditor_sha256':sha(Path(__file__))}
out=H/'C/v261D-round2-hardware-review.json'
with out.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
entry={'time':report['time'],'status':report['status'],'report':str(out.relative_to(M)),'report_sha256':sha(out),'jobs':len(rows),'within_deadline':report['within_deadline'],'scope':report['scope']}
for name in ('C2D','C2A'):
 p=H/(name+'.json')
 with p.with_suffix('.json.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);d=load(p);d['v261_round2_hardware_review']=entry;d['updated_at']=report['time']
  with tempfile.NamedTemporaryFile('w',dir=p.parent,prefix=p.name+'.',delete=False) as f:json.dump(d,f,indent=2);f.write('\n');tmp=f.name
  os.replace(tmp,p)
print(json.dumps(entry,indent=2))
