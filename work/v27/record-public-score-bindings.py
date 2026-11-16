"""Record independently checked user scores and the provisional G1d shipping target."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from autopilot_state import locked
from lifemate.run_io import atomic_json

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

now = datetime.now().astimezone().isoformat()
draft_path = root / 'work/v27/score-bindings/draft.json'
cpath = root / 'outputs/handoff/v22/C/v27C-public-score-bindings.json'
check = json.loads(cpath.read_text())
assert check['verdict'] == 'GO' and check['draft_sha256'] == sha(draft_path)
rows = json.loads(draft_path.read_text())['rows']
for row in rows:
    receipt = root / row['score_receipt']
    old = json.loads(receipt.read_text())
    assert old['public_score'] == row['public_score'] and old['sha256'] == row['sha256']
    row.update(binding_checked_at=check['time'], binding_checker=str(cpath.relative_to(root)),
               binding_checker_sha256=sha(cpath), recorded_at=now)
    atomic_json(receipt, row)
best = rows[0]
assert best['job'] == 'v26a-g1d-first-public-01' and best['public_score'] == 57.65
checkpoint = best['checkpoint']
claims = json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
source_claim = next(c for c in claims if c['job'] == checkpoint['job'])
spec = best['spec']
spec_path = root / 'work/v27/score-bindings/G1d-first-scored-spec.json'
atomic_json(spec_path, spec)
selection = {
    'checkpoint': 'G1d-c360', 'arm': 'G1d', 'sources_seen': 360, 'alpha': 1.0,
    'source_type': 'private_kernel_output', 'source_job': checkpoint['job'],
    'kernel_slug': source_claim['kernel_slug'], 'source_kernel_slug': source_claim['kernel_slug'],
    'notebook_version': source_claim['notebook_version'], 'source_notebook_version': source_claim['notebook_version'],
    'exact_state_path': checkpoint['prefix'], 'adapter_path': checkpoint['prefix'] + '/adapter',
    'training_state_path': checkpoint['prefix'] + '/training.json',
    'adapter_sha256': spec['adapter_sha256'], 'sha256': spec['adapter_sha256']['adapter_model.safetensors'],
    'base_model': 'Qwen/Qwen3-4B-Instruct-2507', 'base_sha256': spec['base_sha256'],
    'asr': best['asr'], 'asr_sha256': spec['asr_sha256']['model.safetensors'],
    'public_file': best['file'], 'public_sha256': best['sha256'], 'public_score': best['public_score'],
    'score': best['public_score'], 'public_watchdog': 50, 'controller_commit': best['controller_commit'],
    'flags': {k: spec['controller'][k] for k in ('recover_empty_search', 'date_table', 'untranslated_fallback')},
    'max_recovery_calls': 3, 'timeouts': best['timeouts_at_50s'],
    'T4_samples_over_27_5s': best['T4_samples_over_27_5s'],
    'score_receipt': best['score_receipt'], 'score_receipt_sha256': sha(root / best['score_receipt']),
    'spec_path': str(spec_path.relative_to(root)), 'spec_sha256': sha(spec_path),
    'public_plan': 'outputs/kaggle/' + best['job'] + '/launch/plan.local.json',
    'collection_receipt': 'outputs/kaggle/' + checkpoint['job'] + '/collected/collection.json',
    'collection_sha256': checkpoint['collection_sha256'], 'source_sha256': best['source_sha256'],
    'selected_at': now, 'policy': 'v27.5', 'prebuild_allowed': True, 'final_selection': False,
    'selection_reason': 'User-reported57.65 exact stack independently bound; first G1 file above56.12. Replacement threshold58.15. Docker parity/C4 remain required.',
    'binding_checker': str(cpath.relative_to(root)), 'binding_checker_sha256': sha(cpath),
    'initializer': 'F5-final c4554', 'ship_timing_public_pass': best['timeouts_at_50s'] <= 1 and best['T4_samples_over_27_5s'] <= 70,
}
bus = root / 'outputs/handoff/v22/A2B.json'
with locked(bus):
    doc = json.loads(bus.read_text())
    if doc.get('best_llm_now', {}).get('checkpoint') != 'G1d-c360':
        doc['v27_prior_best_llm_now'] = doc.get('best_llm_now')
    doc['best_llm_now'] = selection
    doc['v27_shipping_plan'] = {'primary': 'S3 G1d-first c360', 'fallbacks': ['S2-pre F4 CN4', 'S1b'],
        'replacement_public_threshold': 58.15, 'public_budget_remaining': 27, 'controller_commit': best['controller_commit'],
        'S3_seal_due': '2026-11-16T04:00:00+07:00', 'S3_checker_due': '2026-11-16T05:00:00+07:00',
        'S3_handoff_due': '2026-11-16T07:00:00+07:00', 'final_selection_written': False}
    doc['updated_at'] = now
    atomic_json(bus, doc)
results = root / 'outputs/handoff/v22/RESULTS.jsonl'
with locked(results):
    previous = [json.loads(line) for line in results.read_text().splitlines() if line.strip()]
    with results.open('a') as out:
        for row in rows:
            if not any(r.get('job') == row['job'] and r.get('metric') == 'public' for r in previous):
                out.write(json.dumps({**row, 'time': now, 'session': 'V27', 'metric': 'public'}) + '\n')
scores = {r['job']: r['public_score'] for r in rows}
public = root / 'outputs/handoff/v22/PUBLIC.md'
lines = public.read_text().splitlines()
for i, line in enumerate(lines):
    if line.startswith('| [V27] '):
        job = line.split('|')[1].strip().removeprefix('[V27] ')
        path = root / 'outputs/handoff/v22/C' / ('v27C-' + job + '-delivery-v273.json')
        report = json.loads(path.read_text())
        c = report['counters']
        columns = ['[V27] ' + job, report['file'], report['sha256'], c['empty_then_ask'], c['read_only_stops'],
                   c['spurious_write_proxy'], c['samples_over_27_5s_on_t4'], c['timeouts_at_50s'],
                   report['A152']['delta'], report['status'] + ' (v27.3 delivery)', scores.get(job, 'unscored'), str(path.relative_to(root))]
        lines[i] = '| ' + ' | '.join(str(x) for x in columns) + ' |'
    elif line.startswith('[V27.3] The eight files'):
        lines[i] = '[V27.4/v27.5] Only three reviewer files were submitted: G1d-first57.65, G1a-mid56.00, F4 token-recovery55.60. Budget27/30 remains. Six held files are not delivery requests. Timing counts grant no Docker approval. Raw score/file/stack bindings: C/v27C-public-score-bindings.json.'
public.write_text('\n'.join(lines) + '\n')
budget = root / 'outputs/handoff/v22/PUBLIC-BUDGET.md'
text = budget.read_text()
for row in rows:
    text = text.replace(row['sha256'][:8] + '…', row['sha256'])
budget.write_text(text)
print(json.dumps({'best_llm_now': 'G1d-c360', 'public_score': 57.65, 'remaining': 27, 'final_llm_selected': False}))
