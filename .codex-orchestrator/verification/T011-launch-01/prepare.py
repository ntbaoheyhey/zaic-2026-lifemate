import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path('scripts').resolve()))
from autopilot_state import atomic_write, now
from count_model_tensors import audit
from launch_job import active
from lifemate.asr import audio_path, audio_references
from lifemate.data import declared_budget, select_rows

ROOT = Path.cwd()
E = ROOT / '.codex-orchestrator/verification/T011-launch-01'
DATA = Path('/Users/bao/Downloads/train+public_test')
SNAP = Path('outputs/g2-source-01')
PLAN = Path('research/lifemate/g2-audio-plan-01.json')

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def git(*args):
    return subprocess.check_output(['git', *args], text=True).strip()

assert git('branch', '--show-current') == 'codex/lifemate-autopilot'
assert not git('status', '--porcelain')
assert not Path('.codex-orchestrator/STOP').exists()
state = json.loads(Path('outputs/autopilot-state.json').read_text())
assert state['user_paused'] is False
assert not any(active(j) for j in state.get('running_jobs', []))
assert not state['running_jobs']
assert state['best']['id'] == 'C1' and state['best']['flags'] == []
assert state['best']['g1_decided'] and not state['best']['g1_passed']
assert state['dev_b_uses'] == 2 and state['validation_uses'] == 0
original = Path('outputs/splits.json')
assert sha(original) == '5ebddbe4a99ba835766e06f1e033cc9df36d14ed19624f409bd2d8af9b96cfa4'
assert not PLAN.exists() and not SNAP.exists()
manifest = Path('outputs/dev-ab.json')
rows = select_rows(DATA, 'train', manifest, 'dev-A')
ids = [r['id'] for r in rows]
assert len(ids) == len(set(ids)) == 152
selection = hashlib.sha256('\n'.join(ids).encode()).hexdigest()
for name in ('outputs/e1-native-dev-a-gold-01.run.json', 'outputs/p0-control-dev-a-gold-01.run.json'):
    assert json.loads(Path(name).read_text())['selection_sha256'] == selection
audio = sorted({ref for row in rows for ref in audio_references(row)})
audio_hashes = {ref: sha(audio_path(DATA, 'train', ref)) for ref in audio}
sources = {str(p): sha(p) for p in sorted(Path('src/lifemate').glob('*.py'))}
script_names = ['asr_slot_audit.py', 'diagnose_runs.py', 'check_gates.py', 'count_model_tensors.py', 'autopilot_state.py', 'launch_job.py', 'detach_job.py']
scripts = {str(Path('scripts') / n): sha(Path('scripts') / n) for n in script_names}
allowed = json.loads(Path('configs/models.json').read_text())
model_hashes = {}
for key in ('qwen3.5-4b', 'qwen3-asr'):
    model = Path('models') / allowed[key]['directory']
    declared = json.loads((model / 'download-manifest.json').read_text())
    for field in ('repo_id', 'revision', 'base_parameter_count'):
        assert declared[field] == allowed[key][field]
    for p in sorted(model.iterdir()):
        if p.is_file() and p.suffix in {'.json', '.safetensors', '.jinja', '.txt', '.model'}:
            model_hashes[str(p)] = sha(p)
llm = Path('models/qwen3.5-4b-4bit')
asr = Path('models/qwen3-asr-0.6b-8bit')
lm_audit, asr_audit = audit(llm), audit(asr)
budget = declared_budget(llm, asr)
actual = lm_audit['conservative_elements_including_auxiliary'] + asr_audit['conservative_elements_including_auxiliary']
assert lm_audit['conservative_elements_including_auxiliary'] < 5_000_000_000
assert actual < 6_000_000_000 and budget['declared_parameters'] < 6_000_000_000
shutil.copytree('src/lifemate', SNAP / 'lifemate', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
(SNAP / 'scripts').mkdir()
for name in script_names:
    shutil.copy2(Path('scripts') / name, SNAP / 'scripts' / name)
assert all(sha(SNAP / 'lifemate' / Path(p).name) == h for p, h in sources.items())
assert all(sha(SNAP / 'scripts' / Path(p).name) == h for p, h in scripts.items())
data_hashes = {str(p): sha(p) for p in [original, manifest, DATA / 'train/train.jsonl', DATA / 'train/train_tools_catalog.json']}
runtime_hashes = {str(p): sha(p) for p in sorted((DATA / 'train/zaic_tools').rglob('*.py'))}
provenance = {'source_sha256': sources, 'script_sha256': scripts, 'model_sha256': model_hashes, 'data_sha256': data_hashes, 'runtime_sha256': runtime_hashes, 'audio_sha256': audio_hashes, 'ordered_ids': ids}
atomic_write('outputs/g2-audio-provenance-01.json', provenance)
atomic_write('research/lifemate/g2-model-tensor-audit-01.json', {'kind': 'Local MLX tensor header audit, not CUDA certification', 'llm': lm_audit, 'asr': asr_audit, 'declared_total': budget['declared_parameters'], 'conservative_total_including_quantization_auxiliary': actual, 'under_strict_limits': True, 'adapters_or_other_models': []})
members = []
for role, controller, rid, prefix in [('control', 'baseline', 'G2-control-dev-A-audio-01', 'outputs/g2-control-dev-a-audio-01'), ('candidate', 'native', 'E7-C1-dev-A-audio-01', 'outputs/e7-c1-dev-a-audio-01')]:
    output = prefix + '.jsonl'
    assert not any(Path(prefix + x).exists() for x in ('.jsonl', '.traces.jsonl', '.run.json', '.asr.json', '.metrics.json'))
    assert rid not in state['reserved_runs']
    command = ['/usr/bin/env', 'PYTHONPATH=' + str((ROOT / SNAP).resolve()), 'HF_HUB_OFFLINE=1', 'TRANSFORMERS_OFFLINE=1', str(ROOT / '.venv-full/bin/python'), '-m', 'lifemate.cli', 'infer', '--root', str(DATA), '--manifest', str(manifest), '--partition', 'dev-A', '--backend', 'mlx', '--controller', controller, '--model', str(llm), '--asr-model', str(asr), '--asr-backend', 'mlx', '--asr-language', 'Vietnamese', '--timeout', '30', '--max-steps', '10', '--max-tokens', '256', '--context-limit', '16384', '--resume', '--output', output]
    member = {'id': rid, 'role': role, 'controller': controller, 'command': command, 'output': output, 'worker_log': 'outputs/logs/' + Path(prefix).name + '-worker.log', 'supervisor_log': 'outputs/logs/' + Path(prefix).name + '-supervisor.log'}
    members.append(member)
plan = {'id': 'T011-G2-audio-plan-01', 'at': now(), 'task': 'T011', 'goal_link': 'criterion 5', 'source_commit': git('rev-parse', 'HEAD'), 'partition': 'dev-A', 'samples': 152, 'audio_files': len(audio), 'selection_sha256': selection, 'mode': 'live-audio', 'factor': 'Baseline versus frozen C1 native controller; same model, live ASR, IDs and all budgets; all optional flags OFF', 'frozen_best': state['best'], 'members': members, 'launch_order': ['control', 'candidate'], 'source_snapshot': str(SNAP), 'source_sha256': sources, 'script_sha256': scripts, 'model_sha256': model_hashes, 'data_sha256': data_hashes, 'runtime_files': len(runtime_hashes), 'local_provenance': 'outputs/g2-audio-provenance-01.json', 'local_provenance_sha256': sha('outputs/g2-audio-provenance-01.json'), 'tensor_audit': 'research/lifemate/g2-model-tensor-audit-01.json', 'source_lock': 'Keep src/lifemate and supervisor source unchanged while each job runs, for identical launch fingerprints on resume. Inference and later analysis use immutable snapshot; do not edit snapshot.', 'score': 'Timeout-adjusted train proxy, one completed evaluation per run; no official or CUDA quality claim', 'bootstrap': {'repeats': 1000, 'seed': 2026, 'paired_same_ids': True}, 'G2_checks': ['candidate audio score > baseline audio score and paired CI95 lower > 0', 'candidate audio score >= 0.60 * same C1 gold score 29.088345864661655', 'candidate timeouts <= control and P95 <= control + 1 second, including ASR'], 'E8': {'script': str(SNAP / 'scripts/asr_slot_audit.py'), 'partition': 'dev-A', 'transcripts': 'outputs/e7-c1-dev-a-audio-01.asr.json', 'output_dir': 'outputs/e8-c1-dev-a-slot-audit-01', 'required': 'Separate gold-absent from gold-present/asr-lost; report aggregate numeric/date/money losses without printing slot values. No gold fallback for missing ASR.'}, 'E11': 'Conditional only after E8 aggregate evidence that numbers/dates/money are a large lost group; no new ASR model, no unconditional implementation/run', 'budget_before': {'dev_b_uses': 2, 'validation_uses': 0}, 'budget_expected_after': {'dev_b_uses': 2, 'validation_uses': 0}, 'decision': 'planned; E7, E8 and G2 not yet measured'}
atomic_write(PLAN, plan)
preflight = {'at': now(), 'branch': git('branch','--show-current'), 'source_commit': git('rev-parse','HEAD'), 'running_jobs': [], 'STOP': False, 'samples': len(ids), 'audio_files': len(audio), 'sources': len(sources), 'scripts': len(scripts), 'models_hashed': len(model_hashes), 'runtime_files': len(runtime_hashes), 'declared_total': budget['declared_parameters'], 'conservative_total': actual, 'splits_sha256': sha(original), 'queue_sha256': sha('.codex-orchestrator/queue.json'), 'user_prompt_sha256': sha('research/lifemate/codex-cli-resume-prompt.md'), 'journal_sha256_before': sha('research/lifemate/experiments.jsonl'), 'source_snapshot_verified': True, 'both_new_outputs_absent': True, 'same_152_ids_as_both_gold_runs': True, 'plan': str(PLAN)}
atomic_write(E / 'preflight.json', preflight)
print(json.dumps(preflight, ensure_ascii=False))
