"""Aggregate exact-archive s83 C4 evidence; never select the Monday final model."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[6]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s83', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from archive_config_v279 import bound_config, verify_loaded_config

REPO = Path(__file__).resolve().parents[6]


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--content-review', type=Path)
    args = parser.parse_args()
    croot = REPO / 'outputs/handoff/v22/C'
    release = REPO / 'outputs/release/v28-s83'
    out = release / 'final-build-v279'
    context = release / 'context-v279'
    required = {
        'seal': croot / 'v27C-s83-seal-v279.json',
        'parity': croot / 'v27C-s83-full-parity-v281.json',
        'raw': croot / 'v27C-s83-tar-independent-raw.json',
        'archive_config': REPO / 'work/v27/archive-config-v279/s83-config.json',
        'import': croot / 'v27C-s83-k3-import-v279.json',
        'content': (args.content_review or croot / 'v27C-s83-content-v279.json').resolve(),
        'static': croot / 'v27C-s83-static-v279.json',
        'cpu3': croot / 'v27C-s83-cpu3-independent-review.json',
        'k5_checker': croot / 'v27C-s83-final-output-contract-v279.json',
        'k5_producer': out / 'output-contract-producer.json',
        'source': croot / 'v27C-VK2-source.json',
        'dossier': croot / 'v27C-s83-context-v279.json',
        'scores': croot / 'v27C-s83-score-v281.json',
        'built': out / 'image.json', 'archive': out / 'archive-receipt.json',
        'K1': out / 'K1.json', 'K2': out / 'portal-static-precheck.json',
        'K3_producer': out / 'portal-static-check.json',
        'K3_checker': out / 'checker-portal-static-check.json',
    }
    assert required['content'].is_relative_to(croot)
    missing = [str(p.relative_to(REPO)) for p in required.values() if not p.exists()]
    if missing:
        print(json.dumps({'status': 'AWAIT_EXACT_s83_C4_EVIDENCE', 'missing': missing,
                          'mutated': False, 'ship_approved': False}))
        return 2 if args.execute else 0
    if not args.execute:
        print(json.dumps({'status': 'ALL_C4_RECEIPTS_PRESENT_CHECK_REQUIRED', 'mutated': False, 'ship_approved': False}))
        return 0
    target = croot / 'v27C-s83-final-v279.json'
    assert not target.exists(), 'Preserve earlier C4 attempt'
    evidence = {}
    from swap_policy import require_final_choice, require_intake
    require_final_choice('s83')
    intake = require_intake('s83')

    def read(path):
        path = Path(path)
        assert path.resolve().is_relative_to(REPO)
        evidence[str(path.relative_to(REPO))] = sha(path)
        return load(path)

    records = {name: read(path) for name, path in required.items()}
    for name in ('seal', 'parity', 'import', 'content', 'static', 'cpu3', 'k5_checker', 'source', 'dossier', 'scores'):
        assert records[name]['verdict'] == 'GO', name
    for name in ('seal', 'parity', 'import', 'content', 'static', 'cpu3', 'k5_checker', 'source'):
        assert records[name]['separate_checker'], name
    raw, archive, built = records['raw'], records['archive'], records['built']
    archive_config = bound_config(required['archive_config'], raw)
    assert records['import']['archive_config_sha256'] == sha(required['archive_config'])
    manifest = read(context / 'release.json')
    release_pin = sha(context / 'release.json')
    image_id = built['image_id']
    assert records['dossier']['release_sha256'] == sha(release / 'seal-v279/materialized-release-before-seal.json')
    assert records['dossier']['descriptor_sha256'] == sha(context / 'training_code/reproduction.json')
    assert records['dossier']['qualified_release_sha256'] == records['parity']['qualified_release_sha256']
    assert records['scores']['sha256'] == intake['selected']['sha256']
    assert records['scores']['public_score'] == intake['selected']['score'] >= 58.83
    assert manifest['status'] == 'sealed' and manifest['source_commit'] == 'f616445c4b17ac671406813d2f2d62c985e3b3f4'
    for name in ('seal', 'import', 'content', 'static', 'cpu3', 'k5_checker', 'k5_producer', 'built', 'raw'):
        assert records[name]['release_sha256'] == release_pin, name
    for name in ('import', 'content', 'static', 'cpu3', 'k5_checker', 'k5_producer', 'archive', 'K1'):
        assert records[name]['image_id'] == image_id, name
    assert raw['expected_live_image_id'] == image_id
    assert records['import']['raw_scan_sha256'] == records['content']['raw_report_sha256'] == sha(required['raw'])
    assert raw['checksums_match'] and raw['gzip_crc'] == 'PASS' and raw['archive_unchanged_during_inspection']
    assert raw['release_file_matches'] and records['content']['all_layer_versions_reviewed']
    assert records['content']['unresolved_count'] == records['content']['symlinks_under_code'] == 0
    assert records['content']['resolved_count'] == len(raw['candidates'])
    assert all(row['pass'] for row in raw['source_checks'].values()) and all(row['pass'] for row in raw['weights'].values())
    assert not any(raw[key] for key in ('unlisted_model_weights', 'unrecognized_blobs', 'extra_application_files', 'missing_application_files'))
    for path, pin in records['content']['evidence'].items():
        assert sha(REPO / path) == pin
        evidence[path] = pin
    for name in ('K1', 'K2', 'K3_producer', 'K3_checker'):
        assert records[name]['verdict'] == 'PASS', name
    assert records['K3_producer']['errors'] == records['K3_checker']['errors'] == []
    tar = (REPO / archive['archive']).resolve()
    assert tar.parent == out and tar == (REPO / raw['archive']).resolve()
    assert Path(records['K3_producer']['archive']).resolve() == Path(records['K3_checker']['archive']).resolve() == tar
    before = tar.stat()
    digests = {'md5': hashlib.md5(), 'sha256': hashlib.sha256()}
    with tar.open('rb') as stream:
        while chunk := stream.read(8 * 1024 * 1024):
            for digest in digests.values():
                digest.update(chunk)
    after = tar.stat()
    assert (before.st_ino, before.st_mtime_ns, before.st_size) == (after.st_ino, after.st_mtime_ns, after.st_size)
    assert before.st_size == archive['bytes'] == raw['archive_bytes'] == records['import']['bytes']
    for name, digest in digests.items():
        assert digest.hexdigest() == archive[name] == raw[name] == records['import'][name] == records['content'][name]
        assert records['K3_producer']['archive_' + name] == digest.hexdigest()
    assert records['import']['K3_checker_sha256'] == sha(required['K3_checker'])
    loaded_path = out / 'checker-loaded-image.json'
    loaded = read(loaded_path)
    assert sha(loaded_path) == records['import']['loaded_image_sha256']
    image = json.loads(subprocess.check_output(['docker', 'image', 'inspect', image_id]))[0]
    assert image['Id'] == loaded['Id'] == image_id
    assert (image['Os'], image['Architecture']) == ('linux', 'amd64')
    verify_loaded_config(image, archive_config)
    verify_loaded_config(loaded, archive_config)
    assert image['Config']['Cmd'] == ['bash', '/code/predict.sh'] and not image['Config'].get('Entrypoint')
    load_log = out / 'checker-docker-load.log'
    assert 'Loaded image' in load_log.read_text() and sha(load_log) == records['import']['load_log_sha256']
    evidence[str(load_log.relative_to(REPO))] = sha(load_log)
    for role, name in (('producer', 'k5_producer'), ('checker', 'k5_checker')):
        contract = records[name]
        assert contract['verdict'] == ('PRODUCED' if role == 'producer' else 'GO')
        for label in ('K5', 'K5b'):
            check = contract['checks'][label]
            path = out / (label + '-' + role + '.json')
            result = read(path)
            assert sha(path) == check['report_sha256']
            assert check['verdict'] == result['verdict'] == 'PASS' and result['exit_code'] == 0
            assert result['selected_split'] == 'private_test' and result['input'] == result['lines'] == 3
            assert check['sealed_production_entrypoint_reached'] and check['actual_untouched_ToolEnv_hashes_verified'] == 3
            prediction = Path(result['result_dir']) / 'submission.jsonl'
            assert prediction.is_file() and not prediction.is_symlink()
            for suffix, key in (('.jsonl', 'prediction_sha256'), ('.run.json', 'run_sha256'), ('.traces.jsonl', 'trace_sha256')):
                path = prediction.with_suffix(suffix)
                assert sha(path) == check[key]
                evidence[str(path.relative_to(REPO))] = sha(path)
            run = read(prediction.with_suffix('.run.json'))
            assert run['release_sha256'] == release_pin and run['watchdog_seconds'] == 30
            assert run['split'] == 'private_test' and not run['qualification_only'] and not run['cpu_smoke']
    cpu = records['cpu3']
    assert cpu['status'] == 'PASS_CPU3_AND_VM_RESTORATION' and cpu['real_ToolEnv_reexecuted_samples'] == 3
    assert cpu['kit_exit_code'] == 0 and cpu['vm_restoration'] == 'RESTORED'
    assert cpu['network'] == 'none' and cpu['input_readonly']
    cpu_producer = read(out / 'cpu3-receipt.json')
    assert cpu_producer['status'] == 'PASS' and cpu_producer['image_id'] == image_id and cpu_producer['release_sha256'] == release_pin
    for name, key in (('cpu3.log', 'log_sha256'), ('cpu3/submission.jsonl', 'prediction_sha256'), ('cpu3/submission.traces.jsonl', 'trace_sha256')):
        path = out / name
        assert sha(path) == cpu_producer[key]
        evidence[str(path.relative_to(REPO))] = sha(path)
    assert sha(out / 'checker-cpu3-kit.log') == cpu['kit_log_sha256']
    assert sha(out / 'cpu3-container-inspect.json') == cpu['container_inspect_sha256']
    static = records['static']
    assert static['LLM_below5B_total_below6B'] and static['conservative_total_elements'] < 6_000_000_000
    assert static['models']['llm']['conservative_elements'] < 5_000_000_000
    assert not any(static['findings'].values()) and static['symlinks'] == 0
    for model in manifest['models'].values():
        assert model['licence'] and model['release_date'][:10] < '2026-10-26'
    assert manifest['watchdog_seconds'] == 30 and manifest['internal_seconds'] == 27 and manifest['context_limit'] <= 16384
    config = read(context / 'config/controller.json')
    assert config == static['controller_config']
    flags = config['flags']
    assert flags['recover_empty_search'] and flags['date_table'] and not flags['untranslated_fallback'] and config['max_recovery_calls'] == 3
    full_log = REPO / 'work/v27/vk2-full-r02.log'
    assert re.search(r'Ran 2199 tests', full_log.read_text()) and 'OK (skipped=48)' in full_log.read_text()
    for name in ('vk2-ruff-tracked-r02.log', 'vk2-ruff-new-r02.log'):
        path = REPO / 'work/v27' / name
        assert path.read_text().strip() == 'All checks passed!'
        evidence[str(path.relative_to(REPO))] = sha(path)
    evidence[str(full_log.relative_to(REPO))] = sha(full_log)
    for name, pin in records['source']['source_sha256'].items():
        if not name.startswith('tests/'):
            assert sha(context / 'package' / name) == pin
    parity_path = REPO / records['parity']['parity_report']
    parity = read(parity_path)
    assert sha(parity_path) == records['parity']['parity_sha256'] == records['seal']['full_parity_report_sha256']
    assert parity['status'] == 'PASS' and parity['runtime_binding']['status'] == 'PASS'
    assert parity['qualified_release_sha256'] == records['parity']['qualified_release_sha256'] == records['seal']['qualified_release_sha256']
    from parity_contract import checked_plan, source_check_path
    source_review = read(source_check_path('s83'))
    assert source_review['verdict'] == 'GO' and source_review['separate_checker']
    assert sha(source_check_path('s83')) == records['parity']['source_checker_sha256']
    registry = read(REPO / 'work/v27/v281/parity-registry.json')
    jobs = [row for row in registry['jobs'] if row['candidate'] == 's83']
    assert len(jobs) == 5
    raw_parts = {}
    for item in jobs:
        _, _, receipt, job_plan, plan_review = checked_plan('s83', item['job'])
        collected = REPO / 'outputs/kaggle' / item['job'] / 'collected'
        collection = read(collected / 'collection.json')
        raw_check = croot / ('v27C-' + item['job'] + '-raw-v281.json')
        checked_raw = read(raw_check)
        assert checked_raw['verdict'] == 'GO' and checked_raw['separate_checker']
        assert sha(raw_check) == records['parity']['raw_evidence'][item['job']]['raw_checker_sha256']
        assert sha(collected / 'collection.json') == records['parity']['raw_evidence'][item['job']]['collection_sha256']
        assert collection['remote_status'] == 'COMPLETE' and collection['notebook_version'] == 1
        for name, pin in collection['files_sha256'].items():
            assert sha(collected / name) == pin
        assert sha(collected.parent / 'launch/plan.local.json') == receipt['plan_sha256'] == plan_review['plan_sha256'] == collection['plan_sha256']
        assert sha(collected.parent / 'launch/kernel/notebook.ipynb') == receipt['notebook_sha256'] == plan_review['notebook_sha256'] == collection['notebook_sha256']
        assert sha(collected / 'qualified-release.json') == records['parity']['qualified_release_sha256']
        mode, shard = job_plan['mode'], job_plan['shard']
        pred = collected / ('result/jupyter_submission.jsonl' if mode == 'notebook' else 'submission.jsonl')
        raw_parts[mode, shard] = (pred, collected)
    assert set(raw_parts) == {('p50', 0), ('p50', 1), ('p30', 0), ('p30', 1), ('notebook', 0)}
    notebook, notebook_root = raw_parts['notebook', 0]
    cli, _ = raw_parts['p50', 0]
    runtime_pins = {
        'notebook': notebook, 'notebook_cli': cli,
        'notebook_run': notebook.with_suffix('.run.json'), 'notebook_cli_run': cli.with_suffix('.run.json'),
        'notebook_traces': notebook.with_suffix('.traces.jsonl'), 'notebook_cli_traces': cli.with_suffix('.traces.jsonl'),
        'notebook_source': REPO / 'work/v27/v281/qualification/s83/source/predict_notebook.ipynb',
        'executed_notebook': notebook_root / 'executed-notebook.ipynb',
    }
    runtime_pins.update({f'{mode}_run_{shard}': raw_parts[mode, shard][0].with_suffix('.run.json')
                         for mode in ('p50', 'p30') for shard in (0, 1)})
    for key, path in runtime_pins.items():
        assert sha(path) == parity['files_sha256'][key]
        evidence[str(path.relative_to(REPO))] = sha(path)
    p50_path = parity_path.parent / 'p50.jsonl'
    p30_path = parity_path.parent / 'p30.jsonl'
    p30_traces_path = parity_path.parent / 'p30.traces.jsonl'
    reference_path = REPO / records['scores']['file']
    for key, path in (('p50', p50_path), ('p30', p30_path), ('p30_traces', p30_traces_path), ('reference', reference_path)):
        assert sha(path) == parity['files_sha256'][key]
        evidence[str(path.relative_to(REPO))] = sha(path)
    sys.path[:0] = [str(REPO / 'work/v27'), str(REPO / '.worktrees/ship/scripts'), str(REPO / '.worktrees/ship/src')]
    from v28_parity_contract import p50_v28
    from v24_release_parity import p30_comparison, p50_comparison, read_rows
    p50, p30 = read_rows(p50_path, timed=True), read_rows(p30_path, timed=True)
    comparison = p50_v28(read_rows(reference_path, timed=False), p50, [json.loads(s) for s in (parity_path.parent / 'p50.traces.jsonl').read_text().splitlines()])
    production = p30_comparison(p50, p30, traces=[json.loads(s) for s in p30_traces_path.read_text().splitlines()])
    assert comparison['v28_identity_pass'] and comparison == parity['p50']
    assert comparison['identical'] == records['parity']['p50_identical']
    assert production['production_evidence_pass'] and not production['unexpected']
    assert parity['notebook']['predictions_identical'] == 317 and parity['notebook_execution']['cells_executed'] == 4
    for label, validation in parity['kit_validation'].items():
        assert validation['exit_code'] == 0
        path = parity_path.parent / ('parity-' + label + '-kit.log')
        assert sha(path) == validation['log_sha256']
        evidence[str(path.relative_to(REPO))] = sha(path)
    traces_path = parity_path.parent / 'p50.traces.jsonl'
    traces = [json.loads(s) for s in traces_path.read_text().splitlines()]
    assert len(traces) == 634 and [r['id'] for r in p50] == [r['id'] for r in traces]
    timeouts = sum(bool(t.get('watchdog_fired') or t.get('timed_out')) for t in traces)
    slow = sum(row['time'] > 27500 for row in p50)
    assert timeouts == records['parity']['timeouts_at_50s']
    assert slow == records['parity']['T4_over_27_5s']
    assert timeouts <= 1 and slow <= 70
    assert records['parity']['timing_ship_gate_authorized'] and records['parity']['timing_ship_gate_pass']
    assert records['parity']['timing_exception_user_approved'] is False
    evidence[str(traces_path.relative_to(REPO))] = sha(traces_path)
    assert records['scores']['sha256'] == sha(reference_path)
    assert records['scores']['public_score'] == intake['selected']['score'] >= 58.83
    assert intake['selected']['timeouts_at_50s'] <= 1 and intake['selected']['T4_over_27_5s'] <= 70
    assert records['source']['controller_commit'] == '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
    report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO', 'stage': 'C4-s83',
              'scope': 'Exact sealed s83 archive, eligible as a rolling leader. The18:00 selected swap binding is independently verified; final handoff still requires its document check.',
              'archive': str(tar.relative_to(REPO)), 'bytes': before.st_size,
              'md5': archive['md5'], 'sha256': archive['sha256'], 'image_id': image_id,
              'release_sha256': release_pin, 'source_commit': manifest['source_commit'],
              'K1': 'PASS', 'K2': 'PASS', 'K3_producer': 'PASS', 'K3_checker': 'PASS', 'K4': 'PASS',
              'K5_producer': 'PASS', 'K5_checker': 'PASS', 'K5b_producer': 'PASS', 'K5b_checker': 'PASS',
              'P50_identical': comparison['identical'], 'P50_permitted_prefixes': comparison['permitted_hard_timeout_prefixes'],
              'timing_exception_user_approved': False, 'P30_identical': production['identical'],
              'P30_verified_deadline_prefixes': len(production['deadline_prefixes']), 'P30_unexplained': 0,
              'notebook_identical': 317, 'timeouts_at_50s': timeouts, 'T4_over_27_5s': slow,
              'public_score': records['scores']['public_score'], 'public_reference_sha256': sha(reference_path),
              'P50_file': str(p50_path.relative_to(REPO)), 'P50_sha256': sha(p50_path),
              'conservative_parameters': static['conservative_total_elements'],
              'K3_producer_seconds': records['K3_producer']['seconds'],
              'K3_checker_seconds': records['K3_checker']['seconds'],
              'evidence': evidence, 'script_sha256': sha(Path(__file__)), 'separate_checker': True,
              'fresh_archive_hashes_rederived': True, 'final_selection_verified': True,
              'limitations': ['No RTX5090 execution or latency measurement.',
                              'CPU7200s smoke proves execution, not production30s timing.',
                              'The reported public score belongs to the exact-stack P50 reference; production30s output has no separate score.']}
    with target.open('x') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps({key: report[key] for key in ('verdict', 'stage', 'md5', 'bytes', 'scope')}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
