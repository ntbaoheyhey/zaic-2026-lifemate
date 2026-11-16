import json
from pathlib import Path

root=Path(__file__).resolve().parents[2]
load=lambda p:json.loads(Path(p).read_text())
old=load(root/'outputs/handoff/v22/C/reproduction-dossier/reproduction.json')
print(json.dumps({'inherited_stages':[{k:s.get(k) for k in ('id','component','depends_on')} for s in old['stages']]}))
for job in ('v22a-f5-seg02-r02','v26a-g1d-pilot-03','v27b-g1d-first-merge-01'):
    d=root/'outputs/kaggle'/job
    plan=load(d/'launch/plan.local.json')
    meta=next((p for p in (d/'launch/attachment.private.json',d/'launch/kernel/kernel-metadata.json') if p.exists()),None)
    print(json.dumps({'job':job,'plan_keys':list(plan),'assets':plan.get('external_assets'),
        'resume':plan.get('resume'),'init_spec':plan.get('init_spec'),'model':plan.get('model'),
        'config_evaluation':plan.get('config',{}).get('evaluation_spec'),
        'meta_keys':list(load(meta)) if meta else None,
        'dataset_sources':(load(meta).get('datasetDataSources') or load(meta).get('dataset_sources')) if meta else None,
        'kernel_sources':(load(meta).get('kernelDataSources') or load(meta).get('kernel_sources')) if meta else None,
        'inline_files':list(plan.get('files',{})),
        'receipts':[str(p.relative_to(d)) for p in d.glob('launch/*') if p.is_file()]}))
