"""Adapt the existing guarded launcher to the newly authorized idle pilots."""
from pathlib import Path

s = Path('work/v23a/launch-pilot.py').read_text()
def replace(old, new):
    global s
    assert old in s, old
    s = s.replace(old, new)

replace('v234-pilot-inputs.json', 'v23A-idle-pilot-inputs.json')
replace("plan['hard_wall_seconds']==(3600 if a.arm=='P-FRESH-CTL' else 5400)", "plan['hard_wall_seconds']==7200")
start = s.index("assert a.account not in allocation['eval_pool_accounts']+allocation['excluded_accounts']")
end = s.index("assert sha(job/'plan.local.json')", start)
s = s[:start] + '''assert a.account in {'P-F5-CTL':'acc17','P-F5syn':'acc8','P-D1-seed2':'acc9'}.values()
assert a.account == {'P-F5-CTL':'acc17','P-F5syn':'acc8','P-D1-seed2':'acc9'}[a.arm]
assert a.account not in ['acc3','acc4','acc13','acc18','acc19','acc20']
assert a.account not in [r['account'] for r in load(bus/'A2C.json').get('released_to_C',[]) if r.get('status')!='RECLAIMED']
if a.account=='acc9':
    assert any(r['account']=='acc9' and r.get('status')=='RECLAIMED' for r in load(bus/'A2C.json')['released_to_C'])
assert not plan.get('resume') or plan['resume']['parent_job']=='v22a-f5-fri-seg01-r02'
assert plan['pilot']['criterion']==record['pilot']['criterion']
''' + s[end:]
start = s.index("kernels.append(selected_asr['source']['kernel'])")
end = s.index("checkpoint_datasets=[]", start)
s = s[:start] + '''asr_source=selected_asr['source']
assert asr_source.get('dataset') and asr_source['version']==1
for ref in kernels:
    with api.build_kaggle_client() as client:
        assert metadata(client,{'kind':'kernels','ref':ref})['isPrivate']
    pattern='^'+re.escape(spec['adapter_directory']+'/adapter_config.json')+'$'
    files,cursor=api.kernels_output(ref+'/1',str(source_read/'initial'),file_pattern=pattern,quiet=True,force=False,page_size=100)
    assert not cursor and any(sha(p)==spec['adapter_sha256']['adapter_config.json'] for p in files)
asr_ref=asr_source['dataset']
with api.build_kaggle_client() as client:
    asr_meta=metadata(client,{'kind':'datasets','ref':asr_ref})
    assert asr_meta['isPrivate'] and asr_meta['currentVersionNumber']==1
asr_read=source_read/'asr';asr_read.mkdir(exist_ok=True)
api.dataset_download_file(asr_ref,asr_source['evidence_file'],path=asr_read,quiet=True,unzip=True)
assert any(sha(p)==asr_source['evidence_sha256'] for p in asr_read.rglob(asr_source['evidence_file']) if p.is_file())
''' + s[end:]
replace("parent['job']=='v22a-f4-fri-seg01'", "parent['job']=='v22a-f5-fri-seg01-r02'")
replace("sources=checkpoint_datasets+record['dataset_sources']", "sources=checkpoint_datasets+[asr_ref]+record['dataset_sources']")
replace("assert a.account not in allocation.get('eval_pool_account_plan',[]), 'Preserve the two eval accounts'", "assert a.account not in ['acc3','acc4'], 'Preserve the first eval pair; second pair returns after <=2h pilots'")
replace("assert now()+datetime.timedelta(seconds=plan['hard_wall_seconds'],minutes=10)<cutoff", "assert plan['hard_wall_seconds']<=7200")
replace(";120-source pilot;1.5h;registered matched-control gates;exact optimizer/cosine;claim before push.", ";120-source pilot;2h cap;registered matched-control gates;exact optimizer/cosine;claim before push.")
replace("'note':'v23.4 PILOT120 '", "'note':'v23-A 09:30 IDLE PILOT120 '")
compile(s, 'launch-idle-pilot.py', 'exec')
Path('work/v23a/launch-idle-pilot.py').write_text(s)

g = Path('work/v23a/grant-pilot-inputs.py').read_text().replace('v234-pilot-inputs.json','v23A-idle-pilot-inputs.json')
g = g.replace("resources.append(('friday-'+arm+'-selected-asr','kernels',asr['account'],asr['kernel']))", "resources.append(('friday-'+arm+'-selected-asr','datasets' if 'dataset' in asr else 'kernels',asr['account'],asr.get('dataset') or asr['kernel']))")
old = """ transport=transfer_for(parent['job']);assert transport
 resources.append(('pilot-parent-'+arm,'datasets',parent['account'],transport['dataset_ref']))"""
new = """ transport=transfer_for(parent['job'])
 assert transport or parent['last_remote_status']=='COMPLETE'
 resources.append(('pilot-parent-'+arm,'datasets' if transport else 'kernels',parent['account'],transport['dataset_ref'] if transport else parent['kernel_slug']))"""
assert old in g
g = g.replace(old,new)
compile(g, 'grant-idle-pilot-inputs.py', 'exec')
Path('work/v23a/grant-idle-pilot-inputs.py').write_text(g)

u = Path('work/v22/upload-current-inputs.py').read_text()
needle = "exec(compile(prefix[0], 'existing-private-input-upload', 'exec'))"
assert needle in u
u = u.replace(needle,needle+"\nimport runpy\napi.upload_complete = runpy.run_path('work/v23a/chunked-upload.py')['upload_complete']\napi.MAX_UPLOAD_RESUME_ATTEMPTS = 3")
compile(u, 'upload-idle-pilot-inputs.py', 'exec')
Path('work/v23a/upload-idle-pilot-inputs.py').write_text(u)
print('Prepared guarded idle-pilot launch, private input upload and source-access scripts')
