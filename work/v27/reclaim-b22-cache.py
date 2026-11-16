import datetime,hashlib,json,shutil,subprocess,time
from pathlib import Path
root=Path.cwd();dest=root/'work/v27';target=dest/'b22-cache-reclamation.json'
assert not target.exists()
def cmd(args): return subprocess.check_output(args,text=True)
def sha(p): return hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
models=json.loads((dest/'obsolete-package-cache-model-check.json').read_text())
assert models['exact_S1_models'] and models['actual_files']==16
old='lifemate:v24-s1-package-cache'
image=json.loads(cmd(['docker','image','inspect',old]))[0]
assert image['Id']==models['image_id']
assert image['RepoTags']==[old]
assert not cmd(['docker','ps','-a','-q','--filter','ancestor='+image['Id']]).strip()
rows=[json.loads(s) for s in cmd(['docker','image','ls','--no-trunc','--format','{{json .}}']).splitlines()]
protected={r['Repository']+':'+r['Tag']:r['ID'] for r in rows if r['Repository']!='<none>' and r['Repository']+':'+r['Tag']!=old}
archives=[root/'outputs/release/v24-solution1-c21-013',root/'outputs/release/v27-s1b']
stats={str(p.relative_to(root)):[p.stat().st_size,p.stat().st_mtime_ns] for folder in archives for p in folder.glob('*.tar.gz')}
cache_ids=['uwp8uy3bkg2ab8ekwaixq00hh','t6r0ed2318msxx89nql5penpz']
cache={i:cmd(['docker','buildx','du','--verbose','--filter','id='+i]) for i in cache_ids}
assert all('Reclaimable:  true' in s for s in cache.values())
assert 'source.local' in cache[cache_ids[1]] and 'Shared:       false' in cache[cache_ids[1]]
plan={'time':datetime.datetime.now().astimezone().isoformat(),'scope':'only obsolete duplicate package image and identified cache records','image':image['Id'],'tag':old,'caches':cache,'protected_images':protected,'protected_archive_stats':stats,'model_verification_sha256':sha(dest/'obsolete-package-cache-model-check.json'),'restore':'Rebuild intermediate COPY package from retained S1 context; B22 source.local regenerated from unchanged context; sealed S1/S1b images and archives are not removed.'}
(dest/'b22-cache-reclamation-plan.json').write_text(json.dumps(plan,indent=2)+'\n')
before=shutil.disk_usage(root).free/2**30
logs={'image_rm':cmd(['docker','image','rm','--no-prune',old])}
for i in cache_ids: logs[i]=cmd(['docker','buildx','prune','--force','--verbose','--filter','id='+i])
for tag,pin in protected.items(): assert json.loads(cmd(['docker','image','inspect',tag]))[0]['Id']==pin
for path,stat in stats.items():
 p=root/path;assert [p.stat().st_size,p.stat().st_mtime_ns]==stat
report={'time':datetime.datetime.now().astimezone().isoformat(),'status':'PASS','before_GiB':before,'after_GiB':shutil.disk_usage(root).free/2**30,'removed_image':image['Id'],'cache_ids':cache_ids,'logs':logs,'protected_images_verified':len(protected),'protected_archive_stats_unchanged':len(stats),'plan_sha256':sha(dest/'b22-cache-reclamation-plan.json')}
report['freed_gib']=report['after_GiB']-before
target.write_text(json.dumps(report,indent=2)+'\n')
ledger=root/'outputs/cleanup/ledger.jsonl';ledger.parent.mkdir(parents=True,exist_ok=True)
with ledger.open('a') as s:s.write(json.dumps({'time':report['time'],'session':'V27','freed_gib':report['freed_gib'],'df_after_gib':report['after_GiB'],'items':[old]+cache_ids,'receipt':str(target.relative_to(root))})+'\n')
(dest/'obsolete-package-cache.DELETED.json').write_text(json.dumps({**plan,'status':'REMOVED_VERIFIED_DUPLICATE_CACHE','receipt':str(target.relative_to(root))},indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='logs'}))
