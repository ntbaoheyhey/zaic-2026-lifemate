from common import ROOT, HERE, load
prior = load(ROOT / 'outputs/release/v27-g1d-c720/training-dossier-v279/draft.json')
print('draft_fields', list(prior))
for stage in prior['stages'][-2:]:
    print('stage', stage['id'], 'fields', list(stage))
    print('outputs', list(stage['output_files_sha256']))
    print('description', stage['description'])
for key in ('s81', 's82', 's83'):
    plan = load(HERE / 'exports' / ('v27b-' + key + '-merge-01') / 'plan.local.json')
    spec = plan['spec']; parents = [spec, spec['soup']['second'], *spec['soup'].get('additional', [])]
    print(key, [{k: p.get(k) for k in ('job', 'adapter_directory', 'checkpoint_record', 'training_provenance_path')} for p in parents])
    print('spec_fields', sorted(spec))
