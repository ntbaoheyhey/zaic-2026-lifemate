"""Check source-only downloader boundaries; never authorize a real transfer."""
import ast
import hashlib
import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / 'work/v27'))
target = root / 'outputs/handoff/v22/C/v27C-c720-downloader-preparation-v279.json'
assert not target.exists()
names = ('c720_export_contract_v279.py', 'download-c720-v279.py', 'checker/c720-local-weights-v279.py')
pins = {}
for name in names:
    path = root / 'work/v27' / name
    tree = ast.parse(path.read_text())
    pins[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {'exec', 'eval'} for n in ast.walk(tree))
source = root / 'work/v27/download-c720-v279.py'
spec = importlib.util.spec_from_file_location('c720_download_preparation', source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
assert not module.LOCAL.exists()
assert module.JOB == 'v27lb-g1d-c720-merge-01'
assert module.ASR.is_relative_to(root / 'outputs/release/v26-s2-pre')
functions = {n.name: n for n in ast.parse(source.read_text()).body if isinstance(n, ast.FunctionDef)}
calls = [n.func.id for n in ast.walk(functions['main']) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)]
assert 'evidence' in calls and 'native_clone' in calls and 'verify_model' in calls
assert not any(token in source.read_text() for token in ('edit_claims', 'kernels_push', 'force=True', 'os.link('))
assert "terminal['kernel_slug'] + '/1'" in source.read_text()
assert 'count <= size' in source.read_text() and "sha(partial) == qualified['models']['llm']['files_sha256'][name]" in source.read_text()
pending = module.load(root / 'outputs/handoff/v22/LB2A.json')['export_status'] != 'GO'
if pending:
    try:
        module.main()
    except AssertionError as error:
        assert str(error) == 'B must publish verified export GO first'
    else:
        raise AssertionError('Pending B export did not refuse the transfer')
    assert not module.LOCAL.exists()
    assert not (root / 'outputs/handoff/mac-model.lockdir').exists()
receipt = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
           'separate_checker': True, 'scripts_sha256': pins, 'pending_export_refusal_tested': pending,
           'actual_transfer_started': False, 'models_downloaded': False,
           'scope': 'Preparation and pending-export refusal only; actual B export contract, live disk and local tensor result still required.',
           'export_approved': False, 'image_approved': False}
target.write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt))
