"""CPU-only G1 preparation; no dataset rows, environments, or model loads."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now
from check_gates import assess
from launch_job import active, process_identity
from reserve_g1_pair import command_fingerprint

V = Path('.codex-orchestrator/verification/T008-launch-01')
def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def load(path):
    return json.loads(Path(path).read_text())

state = load('outputs/autopilot-state.json')
head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
branch = subprocess.check_output(['git', 'branch', '--show-current'], text=True).strip()
status = subprocess.check_output(['git', 'status', '--porcelain=v1'], text=True)
processes = subprocess.check_output(['ps', '-axo', 'pid,ppid,lstart,command'], text=True)
(V / 'processes-before.txt').write_text(processes)
assert branch == 'codex/lifemate-autopilot'
assert not status
assert not Path('.codex-orchestrator/STOP').exists()
assert state['status'] == 'running' and not state['user_paused']
assert state['dev_b_uses'] == 1 and state['validation_uses'] == 0
assert state['p2_v3']['frozen'] and state['p2_v3']['frozen_best'] == 'C1'
assert state['best']['controller'] == 'native' and state['best']['flags'] == []
assert not state['best']['g1_passed']
assert not state['running_jobs']
assert not any(active(j) for j in state['running_jobs'])
assert process_identity(29817) is None and process_identity(29818) is None
assert not state.get('g1_pairs')

manifest = load('outputs/dev-ab.json')
ids = manifest['partitions']['dev-B']
assert len(ids) == len(set(ids)) == 80
assert not set(ids) & set(manifest['partitions']['dev-A'])
assert not set(ids) & set(load('outputs/splits.json')['partitions']['train'])
assert sha('outputs/splits.json') == state['original_manifest_sha256']
dataset = Path('/Users/bao/Downloads/train+public_test/train/train.jsonl')
assert sha(dataset) == manifest['dataset_sha256']
e1_plan = load('research/lifemate/e3n-experiment-plan.json')
source = {str(p): sha(p) for p in sorted(Path('src/lifemate').glob('*.py'))}
assert source == e1_plan['source_sha256']
model = Path('models/qwen3.5-4b-4bit')
model_hashes = {p.name: sha(p) for p in sorted(model.iterdir()) if p.is_file()}
assert model_hashes == e1_plan['model_sha256']
tensor_audit = load('research/lifemate/p0-model-tensor-audit.json')
assert tensor_audit['under_strict_limits']
assert tensor_audit['llm']['conservative_elements_including_auxiliary'] < 5_000_000_000
assert tensor_audit['conservative_total_including_quantization_auxiliary'] < 6_000_000_000

noop_report = load('outputs/p1-e0-noop-vs-control.json')
noop = next(r['score'] for r in noop_report['runs'] if 'noop' in r['run'])
dev_a = load('outputs/e1-native-vs-control-01.json')
gate = assess(dev_a, 'G1-pre', noop_score=noop)
assert gate['passed']
assert gate['checks'] == load('research/lifemate/v3-regate.json')['reports']['E1']['v3']['G1-pre']['checks']
gate_path = Path('research/lifemate/g1-preflight-gate-01.json')
plan_path = Path('research/lifemate/g1-confirmation-plan-01.json')
snapshot = Path('outputs/g1-source-01/lifemate')
assert not gate_path.exists() and not plan_path.exists() and not snapshot.exists()
snapshot.mkdir(parents=True)
for p in sorted(Path('src/lifemate').glob('*.py')):
    shutil.copy2(p, snapshot / p.name)

members = {}
for role, controller, stem in [('control', 'baseline', 'g1-control-dev-b-gold-01'), ('candidate', 'native', 'g1-c1-dev-b-gold-01')]:
    output = f'outputs/{stem}.jsonl'
    assert not any(Path('outputs').glob(stem + '*'))
    command = ['.venv-full/bin/python', '-m', 'lifemate.cli', 'infer', '--root', '/Users/bao/Downloads/train+public_test', '--manifest', 'outputs/dev-ab.json', '--partition', 'dev-B', '--backend', 'mlx', '--controller', controller, '--model', 'models/qwen3.5-4b-4bit', '--timeout', '30', '--max-tokens', '256', '--resume', '--output', output]
    members[role] = {'id': 'G1-' + ('control' if role == 'control' else 'C1') + '-dev-B-gold-01', 'command': command}

before = {
    'at': now(), 'head': head, 'branch': branch, 'git_status': status,
    'dev_b_uses': state['dev_b_uses'], 'validation_uses': state['validation_uses'],
    'running_jobs': state['running_jobs'],
    'previous_pids': {str(pid): process_identity(pid) for pid in (29817, 29818)},
    'protected_hashes': {p: sha(p) for p in ['outputs/splits.json', '.codex-orchestrator/queue.json', 'research/lifemate/codex-cli-resume-prompt.md']},
    'journal_sha256': sha('research/lifemate/experiments.jsonl'),
    'journal_bytes': Path('research/lifemate/experiments.jsonl').stat().st_size,
}
plan = {
    'pair_id': 'G1-baseline-C1-dev-B-gold-01', 'at': now(), 'task': 'T008',
    'members': members, 'factor': 'controller baseline -> native C1 only; all experimental flags OFF',
    'frozen_best': dict(state['best']), 'p2_frozen': dict(state['p2_v3']),
    'rule_version': 'v3 section7.3', 'partition': 'dev-B', 'samples': 80,
    'mode': 'gold-transcript-train-diagnostic', 'source_commit': head,
    'source_sha256': source, 'source_snapshot': str(snapshot),
    'source_note': 'Same committed source as E3n, all optional flags OFF. Controller diff vs E1 reviewed: additions are gated OFF. Existing tests are software checks, not new quality evidence. Keep live source frozen through BOTH pair members because launch fingerprints include it.',
    'model': load('configs/models.json')['qwen3.5-4b'], 'model_sha256': model_hashes,
    'tensor_audit': 'research/lifemate/p0-model-tensor-audit.json',
    'data_sha256': {'dataset': manifest['dataset_sha256'], 'manifest': sha('outputs/dev-ab.json'), 'splits': sha('outputs/splits.json'), 'ordered_selection': hashlib.sha256('\n'.join(ids).encode()).hexdigest()},
    'reservation_fingerprints': {role: command_fingerprint(m['command']) for role, m in members.items()},
    'dev_a_report': 'outputs/e1-native-vs-control-01.json',
    'dev_a_report_sha256': sha('outputs/e1-native-vs-control-01.json'),
    'dev_a_eligibility': gate, 'noop_score': noop,
    'dev_b_required': {'delta_points_at_least': 5, 'same_direction_as_dev_a': True, 'candidate_timeouts_at_most_control': True, 'candidate_p95_at_most_control_plus_seconds': 1},
    'scoring': 'evaluate with recorded traces; diagnose uses score_with_recorded_timeouts; bootstrap1000 seed2026; keep legacy gate separately',
    'budget_before': {'dev_b_uses': 1, 'validation_uses': 0}, 'budget_after_reservation': {'dev_b_uses': 2, 'validation_uses': 0},
    'budget_policy': 'Pair is exactly one use; journal reservation before either launch and aggregate result per member after completion. Never rerun a completed member/config; resume only identical provenance.',
    'launch_order': ['control', 'candidate'], 'execution': 'Separate detached supervisors, one model job at a time; candidate launched by resumed T008 after control completion. No scheduler.',
    'tests': {'unittest': 225, 'skips': 0, 'ruff': 'PASS', 'ruff_format': 'PASS', 'evidence': str(V)},
    'decision': 'PENDING confirmation; CLI remains baseline; no G1 pass asserted',
}
atomic_write(V / 'before.json', before)
atomic_write(gate_path, gate)
atomic_write(plan_path, plan)
print(json.dumps({'prepared': str(plan_path), 'dev_a_eligibility': gate['passed'], 'samples': 80, 'source_files': len(source), 'model_hashes_verified': len(model_hashes), 'dev_b_uses': state['dev_b_uses']}))
