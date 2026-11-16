"""Independently rederive G1g pilot binding before its authorized G1d soup."""
import json

from measure_public import HERE, ROOT, load, pilot_fallback, raw, sha

JOB = 'v26a-g1g-first-public-01'
stage = HERE / 'checker/g1g-first-for-soup-r02'
target = ROOT / 'outputs/handoff/v22/C/v27C-v27lb-g1g-first-checkpoint.json'
assert not stage.exists() and not target.exists()
review = load(ROOT / 'outputs/handoff/v22/C/v27C-v26a-g1g-first-public-01-delivery-v279-r01.json')
assert review['verdict'] == review['delivery_verdict'] == 'GO'
plan, pre, spec, collected = raw.public_evidence(ROOT, JOB, g1=True)
assert review['spec'] == spec and review['checkpoint'] == plan['g1_checkpoint']
assert review['collection_sha256'] == sha(collected / 'collection.json')
assert review['plan_sha256'] == pre['plan_sha256']
stage.mkdir(parents=True)
measured = pilot_fallback(plan, spec, stage)
binding = plan['g1_checkpoint']
assert all(binding[key] == value for key, value in measured['checkpoint_binding'].items())
assert binding['job'] == 'v26a-g1g-pilot-01' and binding['arm'] == 'G1d'
assert binding['mode'] == 'pilot' and binding['sources_seen'] == 284
assert binding['prefix'] == 'fit/checkpoints/c00000284'
assert measured['pilot_gate'] == 'PASS' and measured['delta'] == review['A152']['delta']
training = load(ROOT / 'outputs/kaggle' / binding['job'] / 'launch/plan.local.json')
g1d = load(ROOT / 'outputs/kaggle/v26a-g1d-pilot-03/launch/plan.local.json')
assert training['init_spec'] == g1d['init_spec']
assert training['config']['arm']['seed'] == 2
assert training['config']['arm_name'] == g1d['config']['arm_name'] == 'G1d'
result = {'time': raw.now(), 'verdict': 'GO', 'job': binding['job'], 'arm': 'G1d', 'variant': 'G1g-seed2',
    'binding': binding, 'adapter_sha256': spec['adapter_sha256'],
    'training_plan_sha256': binding['source_plan_sha256'],
    'collection_sha256': binding['collection_sha256'], 'same_F5_initializer_as_g1d': True,
    'raw_pilot_gate': measured, 'producer_metrics_read': False,
    'scope': 'Exact c284 raw checkpoint and independently re-scored pilot; no new public result or soup launch approval.',
    'source_sha256': sha(__file__)}
raw.atomic_json(target, result)
print(json.dumps({'verdict': 'GO', 'job': binding['job'], 'sources_seen': 284,
                  'pilot_delta': measured['delta'], 'same_F5_initializer_as_g1d': True}))
