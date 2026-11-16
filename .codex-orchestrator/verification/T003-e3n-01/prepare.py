import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now, update_state
from launch_job import active, process_identity

EVIDENCE = Path('.codex-orchestrator/verification/T003-e3n-01')
STATE = Path('outputs/autopilot-state.json')
PLAN = Path('research/lifemate/e3n-experiment-plan.json')

def digest(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()

state = json.loads(STATE.read_text())
assert subprocess.check_output(['git', 'branch', '--show-current'], text=True).strip() == 'codex/lifemate-autopilot'
assert not subprocess.check_output(['git', 'status', '--porcelain'], text=True).strip()
assert not Path('.codex-orchestrator/STOP').exists() and not state['user_paused']
assert not any(active(job) for job in state['running_jobs'])
assert process_identity(9057) is None and process_identity(9058) is None
assert state['best']['id'] == 'C1' and state['best']['flags'] == []
assert state['p2_results']['E2n']['decision'] == 'discard'
assert state['p2_v3']['new_iterations'] == 2 and state['p2_v3']['consecutive_discards'] == 2
assert state['dev_b_uses'] == 1 and state['validation_uses'] == 0
assert digest('outputs/splits.json') == state['original_manifest_sha256']
assert not PLAN.exists()
assert not list(Path('outputs').glob('e3n*'))
for name, marker in [('unittest.log', 'Ran 219 tests'), ('ruff-check.log', 'All checks passed!'), ('ruff-format.log', '106 files already formatted')]:
    assert marker in (EVIDENCE / name).read_text()
full = next(job['command'] for job in state['queue'] if job['id'] == 'E3n-dev-A-gold-01').copy()
smoke = full.copy()
smoke[smoke.index('--manifest')+1] = 'outputs/dev-a-smoke10.json'
smoke[smoke.index('--output')+1] = 'outputs/e3n-smoke-01.jsonl'
control = json.loads(Path('outputs/e1-native-dev-a-gold-01.run.json').read_text())
assert control['status'] == 'complete' and control['samples'] == 152
assert '--ask-continues' not in full and '--normalize-arguments' not in full and '--ask-policy-fix' not in full
assert '--recheck-empty-done' in full and '--resume' in full
source = {str(path): digest(path) for path in sorted(Path('src/lifemate').glob('*.py'))}
snapshot = Path('outputs/e3n-source-01/lifemate')
snapshot.mkdir(parents=True)
for path in source:
    shutil.copy2(path, snapshot / Path(path).name)
plan = {
    'id': 'E3n-recheck-empty-done', 'at': now(),
    'hypothesis': 'One reminder after turn-zero empty completion may recover prematurely omitted actions on native C1.',
    'factor': 'recheck_empty_done only',
    'control': state['best']['gold_output'], 'control_run_sha256': digest('outputs/e1-native-dev-a-gold-01.run.json'),
    'control_metrics_sha256': digest(state['best']['gold_metrics']),
    'commands': {'smoke': smoke, 'full': full},
    'controller': 'native', 'control_flags': [], 'candidate_flags': ['--recheck-empty-done'],
    'inference_source_commit': subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip(),
    'source_sha256': source, 'source_snapshot': str(snapshot),
    'source_note': 'Existing default-off E9/E10 code is present; both flags remain false. Full 219-test suite verifies routing/defaults. No inference source changes for T003.',
    'data_sha256': {path: digest(path) for path in ['outputs/splits.json','outputs/dev-ab.json','outputs/dev-a-smoke10.json']},
    'model': control['models']['llm'],
    'model_sha256': {p.name: digest(p) for p in sorted(Path('models/qwen3.5-4b-4bit').iterdir()) if p.is_file()},
    'tensor_audit': state['model_tensor_audit'],
    'tests': {'unittest': 219, 'skips': 0, 'ruff': 'pass', 'format': 'pass'},
    'gates': 'v3 iteration: paired bootstrap1000 seed2026, identical152 dev-A IDs; empty drop<=2; timeout<=C1 and P95<=C1+1s',
    'budget_before': {'new_iterations': 2, 'consecutive_discards': 2, 'dev_b_uses': 1, 'validation_uses': 0},
    'plateau_action': 'Discard would be the third consecutive discard: freeze best C1 and advance to existing G1/P3/P4 tasks.',
}
atomic_write(PLAN, plan)
atomic_write(EVIDENCE / 'protected-before.json', {
    'queue': digest('.codex-orchestrator/queue.json'),
    'splits': digest('outputs/splits.json'),
    'user_prompt': digest('research/lifemate/codex-cli-resume-prompt.md'),
    'journal_sha256': digest('research/lifemate/experiments.jsonl'),
    'journal_bytes': Path('research/lifemate/experiments.jsonl').stat().st_size,
})
shutil.copy2(STATE, EVIDENCE / 'state.before.json')
shutil.copy2('research/lifemate/HANDOFF.md', EVIDENCE / 'HANDOFF.before.md')
def prepared(old):
    old['queue'].append({'id': 'E3n-smoke-01', 'command': smoke, 'reason': 'Crash-only smoke before E3n native experiment', 'conditions': ['Single model slot free', '219 tests and Ruff passed'], 'status': 'ready'})
    old['t003_verification'] = {'status': 'prepared', 'at': now(), 'plan': str(PLAN), 'evidence': str(EVIDENCE)}
    old['next_step'] = 'T003 E3n: run crash-only smoke10 then full152 with frozen provenance; reserve P2 iteration before full launch.'
    return old
update_state(STATE, prepared)
print(json.dumps({'prepared': str(PLAN), 'source_files': len(source), 'tests': 219, 'model_slot': 'free', 'smoke_samples': 10, 'full_samples': 152}))
