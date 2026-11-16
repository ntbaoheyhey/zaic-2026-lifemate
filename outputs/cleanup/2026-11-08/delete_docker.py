import json,pathlib,subprocess,datetime,os,csv
R=pathlib.Path.cwd();O=R/'outputs/cleanup/2026-11-08'
assert (O/'local-actions-complete.json').exists()
assert not (R/'outputs/handoff/mac-model.lockdir').exists()
protected=['lifemate:pipeline-03-v16-cleanup','lifemate:pipeline-03-main-mmr','lifemate-runtime:v7-c-py313-02']
old=json.loads((O/'docker-inspect-before.json').read_text());live=json.loads(subprocess.check_output(['docker','image','inspect']+protected,text=True))
for x in live:
 expected=next(a for a in old if a['Id']==x['Id']);assert x==expected
row=json.loads((O/'docker-delete-plan.json').read_text());rows=[json.loads(x) for x in (O/'docker-containers-running.jsonl').read_text().splitlines()];retired=[x for x in rows if x['Image']=='lifemate:pipeline-03-v16'];assert len(retired)==2
stamp=lambda:datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7))).isoformat()
def free():s=os.statvfs('/System/Volumes/Data');return s.f_bavail*s.f_frsize
for c in retired:
 data=json.loads(subprocess.check_output(['docker','inspect',c['ID']],text=True))[0];assert not data['State']['Running'] and data['Image']==row['id']
 rec={'path':'docker-container:'+c['Names'],'id':c['ID'],'group':'I','bytes':data.get('SizeRw',0),'deleted_at':stamp(),'reason':'Stopped superseded LifeMate CPU test; logs, diff and inspect saved before removal.','restore':'Rebuild old image with restore_docker.py; recreate container from preserved container-'+c['ID'][:12]+'/inspect.json. Historical logs retained.'}
 with (O/'tombstones.jsonl').open('a') as f:f.write(json.dumps(rec)+'\n');f.flush();os.fsync(f.fileno())
 z=subprocess.run(['docker','rm',c['ID']],capture_output=True,text=True);assert z.returncode==0,z.stderr
 with (O/'actions.tsv').open('a') as f:csv.writer(f,delimiter='\t').writerow([stamp(),'I',rec['path'],1,rec['bytes'],0,'deleted'])
row['deleted_at']=stamp();(O/'docker-v16-image.DELETED.json').write_text(json.dumps(row,indent=2)+'\n')
with (O/'tombstones.jsonl').open('a') as f:f.write(json.dumps(row)+'\n');f.flush();os.fsync(f.fileno())
before=free();z=subprocess.run(['docker','image','rm',row['id']],capture_output=True,text=True);(O/'docker-image-rm.log').write_text(z.stdout+z.stderr);assert z.returncode==0,z.stderr;after=free()
with (O/'actions.tsv').open('a') as f:csv.writer(f,delimiter='\t').writerow([stamp(),'I',row['path'],1,row['bytes'],after-before,'deleted'])
print('Removed superseded v16 image and two stopped containers; shared build cache and protected images untouched.')
