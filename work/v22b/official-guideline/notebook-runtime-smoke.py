import json
from pathlib import Path

import nbformat
from nbclient import NotebookClient

notebook = nbformat.read('/code/predict_notebook.ipynb', as_version=4)
original_cells = len(notebook.cells)
fixture = '''
import sys
sys.path[:0] = ['/code/package/scripts', '/code/package/src', '/fixture-tests']
from pathlib import Path
import v22_release_entrypoint as entry
from v22_release_runtime import ReleaseWatchdog
from test_v22_release_runtime import TestHandler, TestEnvironment

def fixture_prepare(release, inputs, output, **options):
    from v21_offline_guard import install
    install()
    watchdog = ReleaseWatchdog(TestHandler, {}, TestEnvironment, startup=120)
    return entry.ReleaseSession(watchdog, output, {'cpu_smoke': False}, {})

entry.prepare_session = fixture_prepare
entry.select_rows = lambda **_: ([{'id': 'fixture1'}, {'id': 'fixture2'}], 'fixture-only')
'''
comparison = '''
import json
from pathlib import Path
entry.run(Path('/code'), Path('/unused'), Path('/result/submission.jsonl'))
timed = [json.loads(line) for line in Path('/result/jupyter_submission.jsonl').read_text().splitlines()]
normal = [json.loads(line) for line in Path('/result/submission.jsonl').read_text().splitlines()]
assert len(timed) == len(normal) == 2
assert all(type(row['time']) is int and row['time'] >= 0 for row in timed)
assert [{key: value for key, value in row.items() if key != 'time'} for row in timed] == normal
assert all(len(row['tool_calls']) == 1 for row in normal)
'''
notebook.cells.insert(0, nbformat.v4.new_code_cell(fixture))
notebook.cells.append(nbformat.v4.new_code_cell(comparison))
NotebookClient(notebook, timeout=180, kernel_name='python3').execute()
nbformat.write(notebook, '/result/executed-fixture.ipynb')
report = {
    'status': 'PASS',
    'generated_cells_executed': original_cells,
    'samples_per_entrypoint': 2,
    'same_predictions': True,
    'real_spawn_watchdog': True,
    'network': 'Docker --network none and inference socket guard',
    'models_loaded': False,
    'scope': 'Official notebook/runtime plumbing with synthetic handler and ToolEnv fixture; GPU model parity remains pending.',
}
Path('/result/notebook-runtime-smoke.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
