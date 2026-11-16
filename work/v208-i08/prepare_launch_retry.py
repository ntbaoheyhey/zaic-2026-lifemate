from pathlib import Path
s=Path('work/v208-i08/launch.py').read_text()
s=s.replace("('acc9','v20-i08-merge-b-01')", "('acc9','v20-i08-merge-b-02')")
start=s.index("sources=[];kernels=")
end=s.index("q=api.quota_view()",start)
replacement="""transfer=load('work/v208-i08/dataset-transfer/transfer.json')
assert transfer['private'] and transfer['group_editor_verified']
dataset=load('work/v208-i08/dataset-transfer/dataset-attempt.private.json')['ref']
mount=load('outputs/kaggle/v20-i08-mount-dataset-02/collected/mount-probe.json')
assert len(mount['plain_candidates'])==1 and mount['plain_candidates'][0]['matches']
assert len(mount['following_links_candidates'])==1 and mount['following_links_candidates'][0]['matches']
assert all(info['sha256']==load(job/'plan.local.json')['adapter_sha256'][name] for name,info in mount['plain_candidates'][0]['files'].items())
sources=[dataset];kernels=[]
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
 assert metadata(c,{'kind':'datasets','ref':dataset})['isPrivate']
save('source-access.json',{'private':True,'actual_cpu_mount':True,'all_three_hashes_match_B03':True})
"""
s=s[:start]+replacement+s[end:]
s=s.replace("'attempt':1", "'attempt':2")
s=s.replace("assert result['versionNumber']==1", """assert result['versionNumber']==1
assert not result.get('invalidDatasetSources') and not result.get('invalidKernelSources') and not result.get('error')""")
s=s.replace("share('kernels',actual)\nsave('privacy.json'", """share('kernels',actual)
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:
 m=metadata(c,{'kind':'kernels','ref':actual})
 assert m['isPrivate'] and m['enableGpu'] and len(m.get('datasetDataSources',[]))==1
 save('attachment.private.json',m)
save('privacy.json'""")
compile(s,'launch_dataset_retry.py','exec')
Path('work/v208-i08/launch_dataset_retry.py').write_text(s)
print('Prepared I08 launch guarded by actual CPU mount and three matching hashes')
