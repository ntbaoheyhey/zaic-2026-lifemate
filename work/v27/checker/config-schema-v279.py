"""Independently exercise corrected checker policies against the pinned config API."""
import ast
import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
repo = Path(__file__).resolve().parents[3]
here = Path(__file__).parent
bus = repo / 'outputs/handoff/v22'
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
load = lambda path: json.loads(Path(path).read_text())
contexts = {'S2': repo / 'outputs/release/v26-s2-pre/context-v279',
            'S3': repo / 'outputs/release/v27-s3/context-v278'}
before = {name: sha(path / 'release.json') for name, path in contexts.items()}
target = bus / 'C/v27C-config-schema-v279.json'
assert not target.exists()
rules = {
    's2-context-v279.py': ('S2', 's2-context-v279.attempt01.py',
        [("flags = load(context / 'config/controller.json')", "config = load(context / 'config/controller.json')\nflags = config['flags']"),
         ("flags['max_recovery_calls']", "config['max_recovery_calls']")]),
    's3-static-v279.py': ('S3', 's3-static-v279.pre-config-fix.py',
        [("assert config['recover_empty_search'] and config['date_table'] and not config['untranslated_fallback']", "flags = config['flags']\nassert flags['recover_empty_search'] and flags['date_table'] and not flags['untranslated_fallback']")]),
    's3-final-v279.py': ('S3', 's3-final-v279.pre-config-fix.py',
        [("    flags = read(context / 'config/controller.json')\n    assert flags == static['controller_config']", "    config = read(context / 'config/controller.json')\n    assert config == static['controller_config']\n    flags = config['flags']"),
         ("flags['max_recovery_calls']", "config['max_recovery_calls']")]),
}
policies = {}
for name, (kind, previous, replacements) in rules.items():
    prior = (here / previous).read_text()
    expected = prior
    for old, new in replacements:
        assert expected.count(old) == 1
        expected = expected.replace(old, new)
    current = (here / name).read_text()
    assert current == expected, name
    context = contexts[kind]
    manifest = load(context / 'release.json')
    config = load(context / 'config/controller.json')
    assert manifest['status'] == 'qualification'
    api_path = context / 'package/scripts/v26_release_config.py'
    assert sha(api_path) == manifest['source_sha256']['package/scripts/v26_release_config.py']
    spec = importlib.util.spec_from_file_location('pinned_config_' + kind, api_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    selection = module.runtime_selection(context, manifest)
    assert selection['config_sha256'] == sha(context / 'config/controller.json')
    assert all(selection['controller'][key] == value for key, value in config['flags'].items())
    assert selection['controller']['max_recovery_calls'] == config['max_recovery_calls'] == 3
    assert all(selection['weights'][key] == context / value for key, value in config['weights'].items())
    candidates = [node for node in ast.walk(ast.parse(current)) if isinstance(node, ast.Assert)
                  and "flags['recover_empty_search']" in ast.unparse(node.test)]
    assert len(candidates) == 1
    predicate = compile(ast.Expression(candidates[0].test), name, 'eval')

    def accepted(value):
        return eval(predicate, {'__builtins__': {}}, {'config': value, 'flags': value['flags']})

    assert accepted(config)
    rejected = []
    for key in ('recover_empty_search', 'date_table', 'untranslated_fallback'):
        invalid = copy.deepcopy(config)
        invalid['flags'][key] = not invalid['flags'][key]
        assert not accepted(invalid), (name, key)
        rejected.append(key)
    invalid = copy.deepcopy(config)
    invalid['max_recovery_calls'] = 2
    assert not accepted(invalid)
    rejected.append('max_recovery_calls')
    policies[name] = {'sha256': sha(here / name), 'previous_sha256': sha(here / previous),
                     'context': kind, 'config_sha256': selection['config_sha256'],
                     'positive_policy_checks': 1, 'wrong_policy_cases_rejected': rejected}

guards = []
for name, status in [('s3-static-v279.py', 'AWAIT_SEALED_S3_IMAGE'),
                     ('s3-final-v279.py', 'AWAIT_EXACT_S3_C4_EVIDENCE')]:
    log = here / (name.removesuffix('.py') + '-config-fix-guard.log')
    assert not log.exists()
    result = subprocess.run([sys.executable, str(here / name), '--execute'],
                            cwd=repo, capture_output=True, text=True, timeout=30)
    with log.open('x') as stream:
        stream.write(result.stdout + result.stderr)
    record = json.loads(result.stdout)
    assert result.returncode == 2 and record['status'] == status and record['mutated'] is False
    guards.append({'script': name, 'exit_code': 2, 'status': status, 'log_sha256': sha(log)})
assert all(sha(path / 'release.json') == before[name] for name, path in contexts.items())
assert not (bus / 'C/v27C-S3-final-v279.json').exists()
assert not (bus / 'C/v27C-S3-static-v279.json').exists()
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'scope': 'Config interpretation and preparation only; successful full S3 static/C4 paths remain unexecuted.',
          'policies': policies, 'missing_prerequisite_guards': guards,
          'context_release_sha256': before, 'context_unchanged': True,
          'source_changed': False, 'model_loaded': False, 'ship_approved': False,
          'separate_checker': True, 'script_sha256': sha(Path(__file__))}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'verdict': 'GO', 'positive_checks': 3, 'negative_policy_checks': 12,
                  'missing_prerequisite_guards': 2, 'ship_approved': False}))
