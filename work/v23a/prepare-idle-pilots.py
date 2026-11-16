"""Freeze the 09:30-authorized pilots using the existing training paths."""
import base64
import copy
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json
from v22_assets import expand_assets, externalize
from v22_continue import continuation, refresh_evaluation_asr
from v22_jobs import digest, seal
from v22_noisy_switch import refresh_noisy_pools, replacements_from_manifest
from v22_training import epoch_rows
from v23_pilot import configure
from v23_synth_hold import accepted_hold_assets
from v23_synth_prepare import pinned
from v23_synth_train import configure_synth

root = Path.cwd()
bus = root / 'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
manifest_path = bus / 'v23A-idle-pilot-inputs.json'
stage = root / 'work/v23a/idle-pilots'
shared = stage / 'shared-assets'
shared.mkdir(parents=True, exist_ok=True)
assets = {}
for name in subprocess.check_output(['rg', '--files', 'work/v22', 'work/v23a', '-g', 'v22-assets-*.zlib'], text=True).splitlines():
    path = Path(name)
    assets.setdefault(path.name, path)
data = load(bus / 'datasets.json')
asr = load(bus / 'B2A.json')['asr_final']
asr_path = stage / 'asr-selected.json'
atomic_json(asr_path, asr)
assert asr['sha256'].startswith('742ac441')
batches = data['synth_batches']
assert all(b['status'] == 'AS1_PASS' and b['private_group_verified'] and b['uploaded_bytes_verified'] for b in batches)
hold = read_jsonl(pinned(root, batches[0], 'hold'))
assert len(hold) == 100
hold_files = accepted_hold_assets(root, hold)
excluded = set(load(bus / 'C2A.json').get('synth_quality_exclusions', {}).get('row_ids', []))
manifest = load(manifest_path) if manifest_path.exists() else {'session': 'A', 'authority': 'codex-v23-A Current state 09:30; section8 pilot rule', 'created': datetime.now().astimezone().isoformat(), 'arms': {}, 'eval_pool_after_pilots': ['acc3', 'acc4', 'acc8', 'acc17']}
runtime = ['v22_worker.py', 'v22_training.py', 'v22_evaluate.py', 'v22_resume.py', 'v23_synth_train.py', 'v23_synth_hold.py']
for variant, account in [('P-F5-CTL', 'acc17'), ('P-F5syn', 'acc8'), ('P-D1-seed2', 'acc9'), ('P-D5-seed2', 'acc18')]:
    job = 'v23a-' + variant.lower() + '-01'
    output = root / 'kaggle/jobs' / job
    if (output/'cpu-preflight.json').exists():
        plan = load(output/'plan.local.json')
        report = load(output/'cpu-preflight.json')
        assert report['passed'] and report['plan_sha256']==digest((output/'plan.local.json').read_bytes())
        assert plan['pilot']['variant']==variant and report['asr_sha256']==asr['sha256']
        manifest['arms'].setdefault(variant, {'job':job, 'account':account, 'status':'LOCAL_PREPARED', 'control_sha256':report['plan_sha256'], 'asr_shared_assets':str(shared.relative_to(root)), 'dataset_sources':[], 'segment_index':1, 'pilot':plan['pilot'], 'resume':plan.get('resume'), 'asr_record':asr})
        atomic_json(manifest_path, manifest)
        print(json.dumps({'variant':variant,'status':'REUSED_FROZEN_PREPARATION'}),flush=True)
        continue
    assert not output.exists(), 'Preserve partial preparations for diagnosis'
    parent_job = {'P-D1-seed2':'v234a-p-d1-01', 'P-D5-seed2':'v234a-p-d5-01'}.get(variant, 'v22a-f5-fri-seg01-r02')
    parent = load(root / 'kaggle/jobs' / parent_job / 'plan.local.json')
    for asset in parent['external_assets']:
        target = shared / asset['name']
        if not target.exists(): os.link(assets[asset['name']], target)
        assert digest(target.read_bytes()) == asset['sha256']
    if variant.startswith('P-D'):
        plan = copy.deepcopy(parent)
        assert not plan.get('resume')
        plan['config']['arm']['seed'] = 2027
        plan['config']['arm_name'] = variant.removeprefix('P-')
        criterion = {'A152_minimum': 47.32, 'empty_maximum': 68, 'H20_minimum': 55.66666666666666, 'reference': 'P-FRESH-CTL at120 sources; original section8 fresh-arm criteria'}
    else:
        plan = continuation(parent, root / 'outputs/kaggle' / parent_job / 'collected', job)
        assert plan['resume']['next_position']['sources_seen'] == 1646
        criterion = {'role': 'matched F5 control'} if variant == 'P-F5-CTL' else {'SYNTH_HOLD_minimum': 91.8, 'A152_control_margin': -1.0, 'empty_control_allowance': 2, 'control': 'P-F5-CTL', 'matched_total_sources': 1766}
    plan['job'] = plan['config']['job'] = job
    plan = refresh_evaluation_asr(plan, asr_path, Path(asr['metadata_path']), shared)
    if variant == 'P-F5-CTL':
        plan = refresh_noisy_pools(plan, replacements_from_manifest(root, data, plan['config']['arm']), shared, provenance=data['asr'])
        plan['config']['arm_name'] = 'F5-CTL'
    plan = expand_assets(plan, shared)
    payloads = {k: base64.b64decode(v) for k, v in plan['files'].items()}
    config = plan['config']
    if variant == 'P-F5syn':
        noise = load(bus / 'B2A.json')['crossfit_transcripts_wpm']
        assert noise['status'] == 'READY' and noise['leak_check'] == 'pass'
        assert data['asr']['files'][noise['path']] == noise['transcripts_sha256']
        pools = {n: [json.loads(line) for line in payloads[p].splitlines()] for n, p in config['pools'].items()}
        noisy_payload = (root / data['pools']['NOISY_ALL']['training']).read_bytes()
        assert digest(noisy_payload) == data['pools']['NOISY_ALL']['training_sha256']
        pools['NOISY_ALL'] = [json.loads(line) for line in noisy_payload.splitlines()]
        # AS.2 permits downsampling the oversized synthetic pool. Sample source
        # groups from every accepted batch and retain all their eligible views.
        pools['SYNTH'], removed, batch_sampling = [], [], []
        for batch in batches:
            rows = read_jsonl(pinned(root, batch, 'training'))
            removed.extend(r['id'] for r in rows if r['id'] in excluded)
            eligible = [r for r in rows if r['id'] not in excluded]
            parents = {r['parent_id'] for r in eligible}
            rank = lambda value: hashlib.sha256(('F5syn-pilot-2026:'+value).encode()).hexdigest()
            selected_parents = set(sorted(parents, key=rank)[:64])
            chosen = [r for r in eligible if r['parent_id'] in selected_parents]
            pools['SYNTH'].extend(chosen)
            batch_sampling.append({'batch':batch['batch'],'eligible_rows':len(eligible),'selected_rows':len(chosen),'selected_source_groups':len(selected_parents)})
        hold_ids = {r['id'] for r in hold} | {r['parent_id'] for r in hold}
        assert not any(r['id'] in hold_ids or r['parent_id'] in hold_ids for r in pools['SYNTH'])
        assert len({r['id'] for r in pools['SYNTH']}) == len(pools['SYNTH'])
        payloads[config['pools']['NOISY_ALL']] = noisy_payload
        payloads['pools/SYNTH.jsonl'] = b''.join((json.dumps(r, ensure_ascii=False)+'\n').encode() for r in pools['SYNTH'])
        pins = {**config['pool_pins'], 'NOISY_ALL': digest(noisy_payload), 'SYNTH': digest(payloads['pools/SYNTH.jsonl'])}
        config = configure_synth(config, {n: len(rows) for n, rows in pools.items()}, pins, plan['resume']['next_position'], batches)
        config.update(arm_name='F5syn', noisy_pool_provenance=data['asr'], synth_quality_excluded_ids=removed)
        config['synth_sampling'] = {'method':'64 deterministic source groups per accepted batch; all eligible clean/noisy views retained', 'seed_label':'F5syn-pilot-2026', 'batches':batch_sampling, 'eligible_rows':sum(r['eligible_rows'] for r in batch_sampling), 'selected_rows':len(pools['SYNTH']), 'exact_continuation_uses_same_subset':True}
        config['pools']['SYNTH'] = 'pools/SYNTH.jsonl'
        epoch = epoch_rows(config['arm'], pools, 0, set())
        assert config['arm']['datasets']['SYNTH'] / len(epoch) <= .3
        assert {k:v for k,v in config['arm'].items() if k!='datasets'} == {k:v for k,v in parent['config']['arm'].items() if k!='datasets'}
        plan['config'] = config
    if not variant.startswith('P-D'):
        payloads.update(hold_files)
        config.update(synth_hold_bundle='synth-hold', synth_hold_manifest_sha256=digest(hold_files['synth-hold/manifest.json']))
    for name in runtime: payloads['scripts/'+name] = (root/'scripts'/name).read_bytes()
    plan['files'] = {k:base64.b64encode(v).decode() for k,v in payloads.items()}
    plan['pins'] = {k:digest(v) for k,v in payloads.items()}
    plan = configure(plan, sources=120, seconds=7200, synth_hold=not variant.startswith('P-D'))
    plan['pilot'].update(variant=variant, criterion=criterion, authority=manifest['authority'])
    assert plan['config']['planned_updates'] == parent['config']['planned_updates']
    plan = externalize(plan, shared)
    report = seal(plan, payloads['scripts/v22_worker.py'], output)
    report.update(passed=True, pilot=plan['pilot'], exact_continuation_after_pass=True, weights_downloaded=False, asr_sha256=asr['sha256'], planned_updates=plan['config']['planned_updates'])
    atomic_json(output/'cpu-preflight.json', report)
    manifest['arms'][variant] = {'job':job, 'account':account, 'status':'LOCAL_PREPARED', 'control_sha256':report['plan_sha256'], 'asr_shared_assets':str(shared.relative_to(root)), 'dataset_sources':[], 'segment_index':1, 'pilot':plan['pilot'], 'resume':plan.get('resume'), 'asr_record':asr}
    atomic_json(manifest_path, manifest)
    print(json.dumps({'variant':variant,'account':account,'job':job,'cap_hours':2,'synth_batches':len(batches) if variant=='P-F5syn' else 0,'criterion':criterion}), flush=True)
atomic_json(manifest_path, manifest)
