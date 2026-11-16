import json,pathlib
D=pathlib.Path('outputs/cleanup/2026-11-04-v2');a=json.load(open(D/'remote-audit.json'))
print('statuses',{s:sum(x['status']==s for x in a) for s in set(x['status'] for x in a)})
for x in a:
 if x['job'] in ['v6-ft-fast-epoch-01','v7-b-main-resume-01','v7-b-asr2-epoch-01','deploy-c1l3e5-v4-01','v8-r-fastpair-h150-01']:print(x)
for p in pathlib.Path('outputs/kaggle').glob('*/dataset/dataset-metadata.json'):
 if p.parent.joinpath('bundle.tar.gz').exists() or p.parent.joinpath('package').exists():print(str(p),json.load(open(p)).get('id'))
for p in ['outputs/model-research/PhoWhisper-medium/download-manifest.json','outputs/model-research/whisper-large-v3-turbo/download-manifest.json']:
 d=json.load(open(p));print(p,{k:v for k,v in d.items() if k in ['repo_id','revision']})
