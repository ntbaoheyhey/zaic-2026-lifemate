from pathlib import Path
source=Path('work/v208-i10/launch.py').read_text()
source=source.replace("('acc9','v20-i10-merge-cache-b-01')", "('acc12','v20-f1-i10-eval-01')")
a=source.index("transfer=load(");b=source.index("q=api.quota_view()",a)
source=source[:a]+'''parent=load('kaggle/jobs/v20-f1-b-01/kernel/kernel-metadata.json')['id']
assert parent.split('/')[0]==owner
assert str(api.kernels_status(parent).status).split('.')[-1]=='COMPLETE'
with api.build_kaggle_client() as client:
 assert metadata(client,{'kind':'kernels','ref':parent})['isPrivate']
read_dir=Path('work/v208-f1-recheck/source-read');read_dir.mkdir(exist_ok=True)
files,cursor=api.kernels_output(parent+'/1',str(read_dir),file_pattern=r'^epoch-006/fit/adapter/adapter_config[.]json$',quiet=True,force=False,page_size=100)
assert not cursor
p=read_dir/'epoch-006/fit/adapter/adapter_config.json'
assert hashlib.sha256(p.read_bytes()).hexdigest()==load(job/'plan.local.json')['adapter_sha256']['adapter_config.json']
sources=[];kernels=[parent]
save('source-access.json',{'private':True,'parent_complete':True,'actual_metadata_file_read':True,'hash_match':True})
'''+source[b:]
source=source.replace("train-only B03 merged-cached20 inference", "retained F1 epoch6 TF501/train100/H50 I10 inference")
source=source.replace("len(m.get('datasetDataSources',[]))==1", "len(m.get('kernelDataSources',[]))==1")
Path('work/v208-f1-recheck/launch.py').write_text(source)
compile(source,'f1-eval-launch','exec')
