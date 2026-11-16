"""Read-only, aggregate completion audit; never load or invoke an ASR model."""
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path('scripts').resolve()))
from transcribe_training import digest, prepare_provenance, training_selection, validate_records
from lifemate.asr import audio_references
from lifemate.data import select_rows
from autopilot_state import now

EVIDENCE = Path('.codex-orchestrator/verification/T009-safety-blocked-03')
OUT = Path('outputs/p4-train-asr-01')
ROOT = Path('/Users/bao/Downloads/train+public_test')
MANIFEST = Path('outputs/p4-training-partition-01/manifest.json')
ORIGINAL = Path('outputs/splits.json')
MODEL = Path('models/qwen3-asr-0.6b-8bit').resolve()

def read(path):
    return json.loads(Path(path).read_text())

def object_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

checks = {}
def check(name, result):
    checks[name] = bool(result)

before = read(EVIDENCE / 'baseline.json')
state = read('outputs/autopilot-state.json')
launch_report = read('research/lifemate/p4-train-asr-launch-01.json')
launch_provenance_path = Path('.codex-orchestrator/verification/T009-launch-01/provenance.json')
saved = read(launch_provenance_path)
checkpoint = read(OUT / 'checkpoint.json')
transcripts = read(OUT / 'transcripts.json')
report = read(OUT / 'report.json')
prepared, original = read(MANIFEST), read(ORIGINAL)
references, samples = training_selection(ROOT, MANIFEST, ORIGINAL)
current = prepare_provenance(ROOT, MANIFEST, ORIGINAL, MODEL, 'Vietnamese', references, samples)
records = checkpoint['records']
validate_records(records, references)
rows_by_partition = {name: select_rows(ROOT, 'train', MANIFEST, name) for name in ('train', 'train-heldout')}
coverage = {name: {'sources': len(rows), 'fully_covered': sum(all(ref in transcripts and bool(transcripts[ref].strip()) for ref in audio_references(row)) for row in rows)} for name, rows in rows_by_partition.items()}
ids = [row['id'] for rows in rows_by_partition.values() for row in rows]
all_refs = [record['audio'] for record in records]
check('full_expected_counts', samples == 1080 and len(references) == len(records) == len(transcripts) == 3516)
check('unique_original_train_sources', len(ids) == len(set(ids)) == 1080 and set(ids) <= set(original['partitions']['train']))
check('no_original_dev_or_validation_sources', not set(ids).intersection(original['partitions']['dev'] + original['partitions']['validation']))
check('prepared_partition_counts', {name: c['sources'] for name, c in coverage.items()} == {'train': 1026, 'train-heldout': 54})
check('full_source_coverage', sum(c['fully_covered'] for c in coverage.values()) == 1080)
check('ordered_unique_audio', all_refs == references and len(set(all_refs)) == 3516)
check('nonempty_texts', all(isinstance(r['text'], str) and r['text'].strip() for r in records))
check('mapping_matches_checkpoint', transcripts == {r['audio']: r['text'] for r in records})
check('finite_nonnegative_timings', all(math.isfinite(r['elapsed_seconds']) and r['elapsed_seconds'] >= 0 for r in records))
check('completed_artifacts', checkpoint['status'] == report['status'] == 'complete' and report['audio_files'] == 3516)
check('report_path_matches', Path(report['output']).resolve() == (OUT / 'transcripts.json').resolve())
check('timing_sum_matches_report', report['asr_seconds'] == round(sum(r['elapsed_seconds'] for r in records), 4))
check('saved_provenance_file_unchanged', digest(launch_provenance_path) == launch_report['provenance_file_sha256'])
check('current_provenance_matches_launch', current == saved)
check('checkpoint_provenance_matches_launch', checkpoint['provenance'] == saved)
check('report_provenance_matches_launch', report['provenance'] == saved)
check('complete_hash_coverage', len(current['audio_sha256']) == 3516 and len(current['model_sha256']) == 10 and len(current['source_sha256']) == 15)
check('splits_unchanged', digest(ORIGINAL) == before['sha256'][str(ORIGINAL)] == '5ebddbe4a99ba835766e06f1e033cc9df36d14ed19624f409bd2d8af9b96cfa4')
check('readonly_queue_unchanged', digest('.codex-orchestrator/queue.json') == before['sha256']['.codex-orchestrator/queue.json'])
check('user_prompt_unchanged', digest('research/lifemate/codex-cli-resume-prompt.md') == before['sha256']['research/lifemate/codex-cli-resume-prompt.md'])
check('heldout_budget_unchanged', {k: state[k] for k in ('dev_b_uses','validation_uses')} == before['heldout_uses'] == {'dev_b_uses': 2, 'validation_uses': 0})
check('artifact_bytes_unchanged', all(digest(OUT / name) == before['sha256'][str(OUT / name)] for name in ('checkpoint.json','transcripts.json','report.json')))
ps = subprocess.run(['ps','-p','62063,62064','-o','pid=,ppid=,lstart=,command='],capture_output=True,text=True)
check('original_processes_absent', ps.returncode == 1 and not ps.stdout.strip())
check('supervisor_completed_successfully', state['last_job']['id'] == 'P4-train-ASR-01' and state['last_job']['returncode'] == 0)
check('single_model_load', len(checkpoint['loads']) == 1)
check('g3_not_claimed', report['g3_passed'] is False and state['p4_preparation']['g3_passed'] is False)
source_commit = launch_report['source_commit']
source_commit_matches = []
for filename, sha in current['source_sha256'].items():
    rel = Path(filename).resolve().relative_to(Path.cwd())
    payload = subprocess.check_output(['git','show',f'{source_commit}:{rel}'])
    source_commit_matches.append(hashlib.sha256(payload).hexdigest() == sha)
check('source_bytes_match_launch_commit', all(source_commit_matches))
journal = [json.loads(line) for line in Path('research/lifemate/experiments.jsonl').read_text().splitlines()]
check('one_launch_record_one_final', sum(r['id'] == 'P4-train-ASR-01-launch-01' for r in journal) == 1 and sum(r['id'] == 'P4-train-ASR-01' for r in journal) == 1)
tensor = read('.codex-orchestrator/verification/T009-launch-01/tensor-audit.json')
check('pinned_model_budget_audit_passed', tensor['under_strict_limits'] is True and tensor['declared_total'] < 6000000000 and tensor['conservative_total_including_quantization_auxiliary'] < 6000000000)
completion = read('research/lifemate/p4-train-asr-completion-01.json')
check('original_result_artifact_hashes_match', all(digest(path) == sha for path, sha in completion['artifact_sha256'].items()))
check('original_result_coverage_matches', coverage == completion['coverage'] and samples == completion['source_samples'] and len(records) == completion['audio_files'])
check('original_result_commit_present', subprocess.run(['git','merge-base','--is-ancestor','5b592f0ddfc8ecb179b3799d80e3a784d5c8321b','HEAD'], capture_output=True).returncode == 0)
check('raw_artifacts_gitignored', all(subprocess.run(['git','check-ignore','--quiet',str(OUT/name)], capture_output=True).returncode == 0 for name in ('checkpoint.json','transcripts.json','report.json')))
check('no_raw_artifacts_tracked', not subprocess.check_output(['git','ls-files',str(OUT)],text=True).strip())
check('journal_bytes_unchanged', digest('research/lifemate/experiments.jsonl') == before['sha256']['research/lifemate/experiments.jsonl'])
audit = {
    'run_id': 'P4-train-ASR-01', 'checked_at': now(), 'passed': all(checks.values()), 'checks': checks,
    'coverage': coverage, 'audio_files': len(records), 'source_samples': samples,
    'asr_seconds': report['asr_seconds'], 'supervisor_elapsed_seconds': state['last_job']['elapsed_seconds'],
    'created_at': checkpoint['created_at'], 'completed_at': checkpoint['completed_at'],
    'model_loads': len(checkpoint['loads']), 'model_load_seconds': sum(item['seconds'] for item in checkpoint['loads']),
    'source_commit': source_commit, 'worker_report_commit': report['commit'],
    'artifact_sha256': {str(OUT / name): digest(OUT / name) for name in ('checkpoint.json','transcripts.json','report.json')},
    'provenance_file_sha256': digest(launch_provenance_path),
    'audio_fingerprints_sha256': object_hash(current['audio_sha256']),
    'source_fingerprints_sha256': object_hash(current['source_sha256']),
    'model_fingerprints_sha256': object_hash(current['model_sha256']),
    'ordered_source_ids_sha256': object_hash(ids), 'ordered_audio_references_sha256': object_hash(references),
    'manifest_sha256': current['manifest_sha256'], 'original_manifest_sha256': current['original_manifest_sha256'],
    'dataset_sha256': current['dataset_sha256'], 'model': current['model'],
    'hash_counts': {'audio': len(current['audio_sha256']), 'model': len(current['model_sha256']), 'source': len(current['source_sha256'])},
    'quality_or_live_latency_claim': False, 'g3_passed': False,
}
(EVIDENCE / 'completion-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'passed': audit['passed'], 'checks_passed': sum(checks.values()), 'checks_total': len(checks), 'sources': samples, 'audio_files': len(records), 'coverage': coverage, 'asr_seconds': report['asr_seconds']}))
print('FAILURES', [name for name, passed in checks.items() if not passed])
raise SystemExit(0 if audit['passed'] else 1)
