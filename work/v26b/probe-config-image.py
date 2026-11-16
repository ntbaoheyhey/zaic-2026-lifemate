"""Offline synthetic probe of the packaged config-to-controller path."""
import copy
import hashlib
import importlib.metadata
import json
import pathlib
import sys
import tempfile

sys.path[:0] = ['/code/package/scripts', '/code/package/src']
from v22_release_entrypoint import release_selection, verify_release
from v22_release_model import ReleaseSample
from v22_release_reproduction import verify
from v26_release_config import CONFIG_PATH

root = pathlib.Path('/code')
release = verify_release(root, qualification_only=True)
verify(root, release)
selected = release_selection(root, release)
assert selected['controller']['recover_empty_search'] is True
assert selected['controller']['date_table'] is False
assert selected['controller']['untranslated_fallback'] is False
assert (selected['controller']['timeout'], selected['controller']['soft_deadline_seconds']) == (30, 27)
catalog = {'fixture.search': {
    'name': 'fixture.search', 'kind': 'read',
    'parameters': {'type': 'object', 'properties': {'query': {'type': 'string'}}, 'required': []},
}}


class Environment:
    def __init__(self):
        self.calls = []

    def validate(self, name, args):
        return {'ok': name in catalog and isinstance(args.get('query'), str)}

    def call(self, name, args):
        self.calls.append({'name': name, 'arguments': copy.deepcopy(args)})
        return {'ok': True, 'items': [] if len(self.calls) == 1 else [{'id': 'synthetic'}]}

    def get_tool_calls(self):
        return copy.deepcopy(self.calls)

    def get_state_hash(self):
        return 'synthetic-state'

    def get_state(self):
        raise AssertionError('Hidden state access is prohibited')


cases = []
with tempfile.TemporaryDirectory() as directory:
    scratch = pathlib.Path(directory)
    split = scratch / 'public_test'
    split.mkdir()
    (split / 'public_test_tools_catalog.json').write_text(json.dumps({
        'apps': [{'tools': list(catalog.values())}],
    }))
    row = {'id': 'synthetic', 'audio': 'audio/missing.wav', 'history': [],
           'context': {'installed_apps': {'fixture': {'tools': list(catalog)}}}}
    for enabled in (False, True):
        # A new hash-bound config controls this temporary synthetic fixture.
        # The image's config and qualified source are never mutated.
        config = json.loads((root / CONFIG_PATH).read_text())
        config['flags']['recover_empty_search'] = enabled
        config_path = scratch / CONFIG_PATH
        config_path.parent.mkdir(exist_ok=True)
        raw = json.dumps(config).encode()
        config_path.write_bytes(raw)
        manifest = copy.deepcopy(release)
        manifest['source_sha256'][CONFIG_PATH] = hashlib.sha256(raw).hexdigest()
        choice = release_selection(scratch, manifest, require_models=False)
        replies = iter(['<tool_call>' + json.dumps({
            'name': 'fixture.search', 'arguments': {'query': 'violet emerald amber'},
        }) + '</tool_call>', 'Finished'])
        sample = ReleaseSample({'root': str(scratch), 'split': 'public_test',
                                'config': choice['controller']},
            asr=lambda paths: ['synthetic request' for _ in paths],
            llm=lambda *args, replies=replies, **kwargs: next(replies))
        env = Environment()
        sample.sample_environment = lambda *_, env=env: env
        result = sample(row, lambda *_: None)
        calls = result['prediction']['tool_calls']
        assert calls == env.get_tool_calls()
        assert len(calls) == (2 if enabled else 1), result
        assert calls[0]['arguments']['query'] == 'violet emerald amber'
        if enabled:
            assert calls[1]['arguments']['query'] == 'violet emerald'
        assert not result['trace']['execution_error']
        cases.append({'recovery': enabled, 'actual_tool_calls': len(calls),
                      'status': 'PASS', 'hidden_state_read': False})
import torch
observed = {'torch': torch.__version__, 'cuda': torch.version.cuda,
            'cuda_arch_flags': torch._C._cuda_getArchFlags(),
            **{n: importlib.metadata.version(n) for n in ['transformers', 'jupyterlab', 'ipykernel']}}
assert 'sm_120' in observed['cuda_arch_flags'].split()
assert tuple(map(int, observed['cuda'].split('.')[:2])) <= (13, 2)
print(json.dumps({'status': 'PASS', 'source_files': len(release['source_sha256']),
    'configured_recovery': selected['controller']['recover_empty_search'],
    'production_limits': [30, 27, 16384], 'synthetic_cases': cases, 'runtime': observed,
    'model_inference': False, 'GPU_parity': False, 'controller_frozen': False,
    'production_seal': False, 'network': 'none'}))
