"""Resume qualified model downloads with sixteen bounded HTTP range streams."""
import concurrent.futures
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

import requests

sys.path[:0]=['.worktrees/ship/scripts','.worktrees/ship/src']
from lifemate.run_io import atomic_json
from v20_g1_evaluate import sha

root=Path('outputs/release/v22-solution1')
context=root/'download/release'
load=lambda p:json.loads(Path(p).read_text())
release=load(context/'release.json')
job='v22b-release-cuda20-s1-01'
claim=next(c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==job)
assert claim['session']=='V22B' and claim['status']=='done'
assert sha(context/'release.json')==load('outputs/kaggle/'+job+'/collected/parity.json')['release_sha256']
assert shutil.disk_usage(root).free/2**30>=95
folder=Path(load('kaggle/accounts.local.json')[claim['account']]).expanduser()
os.environ['KAGGLE_CONFIG_DIR']=str(folder)
os.environ['KAGGLE_API_TOKEN']=(folder/'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
from kagglesdk.kernels.types.kernels_api_service import ApiListKernelSessionOutputRequest
api=KaggleApi();api.authenticate()
owner,slug,version=api.parse_kernel_string(claim['kernel_slug']+'/1')
names={'release/package/models/llm/'+n:h for n,h in release['models']['llm']['files_sha256'].items() if n.endswith('.safetensors')}
items={};cursor=None
with api.build_kaggle_client() as client:
    while True:
        request=ApiListKernelSessionOutputRequest()
        request.user_name=owner;request.kernel_slug=slug;request.version_label=api._kernel_version_label(version)
        api._set_paging(request,100,cursor)
        response=client.kernels.kernels_api_client.list_kernel_session_output(request)
        items.update({f.file_name:f for f in response.files if f.file_name in names})
        cursor=response.next_page_token
        if len(items)==len(names) or not cursor:break
assert set(items)==set(names)
stage=root/'range-download'
stage.mkdir(exist_ok=True)
records=[];tasks=[]
for remote,item in items.items():
    target=root/'download'/remote
    expected=names[remote]
    if target.is_file() and sha(target)==expected:continue
    with requests.get(item.url,headers={'Range':'bytes=0-0','Accept-Encoding':'identity'},stream=True,timeout=(30,60)) as response:
        assert response.status_code==206, 'Exact byte ranges are required'
        match=re.fullmatch(r'bytes 0-0/(\d+)',response.headers.get('Content-Range',''))
        assert match
        total=int(match[1])
    identity=stage/(target.name+'.identity.json')
    if identity.exists():
        record=load(identity)
        assert record['total']==total and record['sha256']==expected
        assert target.stat().st_size==record['prefix_bytes'] and sha(target)==record['prefix_sha256']
    else:
        prefix=target.stat().st_size if target.exists() else 0
        if prefix:
            marker=load(target.with_name(target.name+'.kaggle-partial'))
            assert marker['size']==total and 0<prefix<total
        record={'name':target.name,'total':total,'sha256':expected,'prefix_bytes':prefix,'prefix_sha256':sha(target) if prefix else None}
        atomic_json(identity,record)
    record['target']=target
    record['parts']=[]
    for start in range(record['prefix_bytes'],total,256*1024**2):
        end=min(start+256*1024**2,total)-1
        part=stage/(target.name+f'.{start}-{end}.part')
        record['parts'].append(part)
        tasks.append((item.url,total,start,end,part))
    records.append(record)
print(json.dumps({'mode':'range-resume','streams':16,'shards':len(records),'parts':len(tasks),'preserved_prefix_bytes':sum(r['prefix_bytes'] for r in records),'remaining_bytes':sum(r['total']-r['prefix_bytes'] for r in records)}),flush=True)

def fetch(task):
    url,total,start,end,part=task
    receipt=part.with_suffix(part.suffix+'.json')
    if receipt.exists():
        saved=load(receipt)
        assert part.stat().st_size==end-start+1 and sha(part)==saved['sha256']
        return saved
    last_error=''
    for attempt in range(3):
        offset=part.stat().st_size if part.exists() else 0
        assert 0<=offset<=end-start+1
        if offset==end-start+1:break
        begin=start+offset
        try:
            with requests.get(url,headers={'Range':f'bytes={begin}-{end}','Accept-Encoding':'identity'},stream=True,timeout=(30,60)) as response:
                assert response.status_code==206, 'Unexpected HTTP status '+str(response.status_code)
                assert response.headers.get('Content-Range')==f'bytes {begin}-{end}/{total}', 'Server range mismatch'
                with part.open('ab') as output:
                    for block in response.iter_content(1024**2):
                        if block:output.write(block)
                    output.flush();os.fsync(output.fileno())
            assert part.stat().st_size==end-start+1, 'Incomplete range'
            break
        except Exception as error:
            last_error=type(error).__name__
    else:raise RuntimeError('Range download failed after three attempts: '+last_error)
    assert part.stat().st_size==end-start+1
    result={'part':part.name,'start':start,'end':end,'bytes':end-start+1,'sha256':sha(part)}
    atomic_json(receipt,result)
    return result

with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
    futures=[pool.submit(fetch,t) for t in tasks]
    completed=0
    for future in concurrent.futures.as_completed(futures):
        result=future.result();completed+=1
        assert shutil.disk_usage(root).free/2**30>=60
        print(json.dumps({'parts_complete':completed,'parts_total':len(tasks),'part':result['part']}),flush=True)

for record in records:
    target=record['target']
    assembled=target.with_name(target.name+'.assembled')
    assert not assembled.exists(), 'Inspect an interrupted assembly before replacing it'
    with assembled.open('xb') as output:
        if record['prefix_bytes']:
            assert target.stat().st_size==record['prefix_bytes'] and sha(target)==record['prefix_sha256']
            with target.open('rb') as source:shutil.copyfileobj(source,output,8*1024**2)
        for part in record['parts']:
            assert sha(part)==load(part.with_suffix(part.suffix+'.json'))['sha256']
            with part.open('rb') as source:shutil.copyfileobj(source,output,8*1024**2)
        output.flush();os.fsync(output.fileno())
    assert assembled.stat().st_size==record['total'] and sha(assembled)==record['sha256']
    assembled.replace(target)
    marker=target.with_name(target.name+'.kaggle-partial')
    if marker.exists():marker.unlink()
    for part in record['parts']:part.unlink()
    print(json.dumps({'shard_verified':target.name,'bytes':record['total']}),flush=True)
atomic_json(root/'range-download-receipt.json',{'status':'PASS','time':datetime.datetime.now().astimezone().isoformat(),'shards':len(records),'source_job':job,'whole_file_sha256_verified':True,'urls_stored':False})
