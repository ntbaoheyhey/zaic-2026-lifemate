"""Separate review of conditional host copies and missing-prerequisite refusals."""
import ast
import json
import subprocess
import sys
from common import ROOT, HERE, load, sha, write, now
from derive_swap_tools import FILES


def functions(code, names):
    return {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(code).body
            if isinstance(n, ast.FunctionDef) and n.name in names}


def check(key):
    out = HERE / 'swap-tools' / key
    record = load(out / 'derivation.json')
    assert record['candidate'] == key and not record['executed']
    assert len(record['files']) == len(FILES) == 18
    codes = {}
    for row in record['files']:
        original, path = ROOT / row['original'], out / row['path']
        assert sha(original) == row['original_sha256'] and sha(path) == row['sha256']
        code = path.read_text(); compile(code, str(path), 'exec')
        assert 'v27C-c720-' not in code and 'outputs/release/v27-g1d-c720' not in code
        assert 'timing_authority(' not in code and "['lanes']['A']" not in code
        codes[row['path']] = code
    # The fragile archive and classification routines retain exact ASTs.
    for filename, selected in [('extract-c720-archive-config-v279.py', {'extract_config'}),
                               ('checker/c720-content-v279.py', {'fingerprint', 'classify'}),
                               ('checker/c720-static-v279.py', {'headers'})]:
        assert functions((ROOT / 'work/v27' / filename).read_text(), selected) == functions(codes[filename.replace('c720', key)], selected)
    downloader = codes['download-' + key + '-v279.py']
    for term in ('free - llm_bytes >= 95', 'free - llm_bytes - image_reserve >= 95',
                 'free - llm_bytes - image_reserve - tar_reserve >= 80', 'native_clone(original, target)',
                 'count <= size', 'count == size and sha(partial)', 'lock.mkdir()'):
        assert term in downloader
    materialize = codes['materialize-' + key + '-v279.py']
    assert f'C/v27C-{key}-parity-source-v281.json' in materialize
    assert f'C/v27C-{key}-dossier-v281.json' in materialize
    assert 'native_clone(original, target)' in materialize and 'os.link(' not in materialize
    seal = codes['seal-' + key + '-v28.py']
    assert 'timing_ship_gate_authorized' in seal and 'qualification(release,' in seal
    assert f'C/v27C-{key}-full-parity-v281.json' in seal
    build = codes['build-' + key + '-v279.py']
    assert "require_final_choice('" + key + "')" in build
    assert build.index('require_final_choice(') < build.index("['docker', 'build'")
    assert 'free / 2**30 >= 95' in build and 'lock.mkdir()' in build and '22:00:00+07:00' in build
    assert "('K5b', 'k5-private-public-mini')" in codes['run-k5-' + key + '-v279.py']
    assert "'restore'" in codes[key + '-smoke-driver-v279.py'] and 'finally:' in codes[key + '-smoke-driver-v279.py']
    assert 'bound_config(config_path, raw)' in codes['checker/' + key + '-k3-import-v279.py']
    assert 'verify_loaded_config(image, archive_config)' in codes['checker/' + key + '-k3-import-v279.py']
    assert 'free>=95' in codes['checker/' + key + '-k3-import-v279.py']
    contract = out / (key + '_export_contract_v279.py')
    assert sha(contract) == record['contract_sha256'] and "require_intake('" + key + "')" in contract.read_text()
    tests = (HERE / 'swap-policy-tests.log').read_text()
    assert 'Ran 3 tests' in tests and tests.rstrip().endswith('OK')
    logs = out / 'refusal-checks'; logs.mkdir()
    names = [('materialize-' + key + '-v279.py', []), ('seal-' + key + '-v28.py', []),
             ('build-' + key + '-v279.py', []), ('checker/' + key + '-static-v279.py', []),
             ('export-' + key + '-v279.py', []), ('checker/' + key + '-tar-scan-v279.py', ['--repo', str(ROOT)]),
             ('extract-' + key + '-archive-config-v279.py', []), ('checker/' + key + '-k3-import-v279.py', []),
             ('checker/' + key + '-content-v279.py', [])]
    lock = ROOT / 'outputs/handoff/mac-model.lockdir/owner.json'
    before = sha(lock) if lock.exists() else None
    results = []
    for name, extra in names:
        result = subprocess.run([sys.executable, str(out / name), *extra, '--execute'], cwd=ROOT,
                                capture_output=True, text=True, timeout=30)
        (logs / (name.replace('/', '-') + '.log')).write_text(result.stdout + result.stderr)
        assert result.returncode == 2 and not result.stderr, (name, result.stdout, result.stderr)
        report = json.loads(result.stdout)
        assert report['mutated'] is False
        results.append({'script': name, 'missing_prerequisite_refused': True})
    assert not (ROOT / 'outputs/release' / ('v28-' + key)).exists()
    assert (sha(lock) if lock.exists() else None) == before
    write(ROOT / 'outputs/handoff/v22/C' / f'v27C-{key}-swap-preparation-v281.json', {
        'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True, 'candidate': key,
        'scripts_sha256': {r['path']: r['sha256'] for r in record['files']},
        'contract_sha256': sha(contract), 'policy_sha256': sha(HERE / 'swap_policy.py'),
        'refusals': results, 'tests': 3, 'actual_model_or_Docker_calls': False,
        'scope': 'Conditional transfer/context/seal/build/K/CPU3/archive tools only; C4 and final-choice writer still require separate preparation',
        'image_approved': False, 'C4_approved': False})
    print(json.dumps({'candidate': key, 'verdict': 'GO', 'host_scripts': 19, 'refusals': len(results), 'C4_prepared': False}))


if __name__ == '__main__':
    check(sys.argv[1])
