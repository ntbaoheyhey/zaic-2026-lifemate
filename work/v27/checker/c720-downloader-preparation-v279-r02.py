"""Check corrected actual export contract and pre-transfer refusal boundaries."""
import importlib.util
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / 'work/v27'))
import c720_export_contract_v279 as contract

target = contract.BUS / 'C/v27C-c720-downloader-preparation-v279-r02.json'
assert not target.exists() and not contract.LOCAL.exists()
qualified, terminal, pins = contract.evidence()
source = root / 'work/v27/download-c720-v279.py'
spec = importlib.util.spec_from_file_location('c720_download_check_r02', source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
actual_load = contract.load
negative = []
def pending(path):
    result = actual_load(path)
    if path == contract.BUS / 'LB2A.json':
        result['export_status'] = 'RUNNING'
    return result
with patch.object(contract, 'load', side_effect=pending):
    try:
        module.main()
    except AssertionError as error:
        assert str(error) == 'B must publish verified export GO first'
        negative.append('pending_export_refused_before_local_output')
    else:
        raise AssertionError('Pending export accepted')
assert not contract.LOCAL.exists() and not (root / 'outputs/handoff/mac-model.lockdir').exists()
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO', 'separate_checker': True,
    'supersedes_preparation_only': 'C/v27C-c720-downloader-preparation-v279.json',
    'actual_export_bindings': pins, 'model_bytes': sum(sum(r['files_bytes'].values()) for r in qualified['models'].values()),
    'scripts_sha256': {name: contract.sha(root / 'work/v27' / name) for name in (
        'c720_export_contract_v279.py', 'download-c720-v279.py', 'checker/c720-local-weights-v279.py')},
    'negative_cases': negative, 'free_gib': shutil.disk_usage(root).free / 2**30,
    'scope': 'Corrected downloader and actual export inputs only; execution rechecks disk and requires separate tensor result.',
    'actual_transfer_started': False, 'image_approved': False}
target.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
