import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path('scripts').resolve()))
from autopilot_state import atomic_write, now, update_state

E = Path('.codex-orchestrator/verification/T009-final-01')
def read(p):
    return json.loads(Path(p).read_text())
def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def git(*args):
    return subprocess.check_output(['git', *args], text=True).strip()
def atomic_text(path, text):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    with os.fdopen(fd, 'w') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

b = read(E / 'baseline.json')
a = read(E / 'completion-audit.json')
pre = read(E / 'acceptance.json')
head = git('rev-parse', 'HEAD')
remote = (E / 'remote.log').read_text().split()[0]
at = now()
paths = ['research/lifemate/HANDOFF.md', 'research/lifemate/experiments.jsonl', 'research/lifemate/p4-train-asr-completion-01.json']
checks = {
    'precommit_checks_passed': pre['passed_precommit'],
    'coverage_and_full_provenance_passed': a['passed'],
    'remote_matches_local_commit': remote == head,
    'correct_branch': git('branch', '--show-current') == 'codex/lifemate-autopilot',
    'working_tree_clean': git('status', '--porcelain') == '',
    'only_aggregate_report_journal_handoff_committed': set(git('diff-tree', '--no-commit-id', '--name-only', '-r', head).splitlines()) == set(paths),
    'committed_files_match_worktree': all(subprocess.check_output(['git', 'show', head + ':' + p]) == Path(p).read_bytes() for p in paths),
    'tested_source_unchanged': set(git('diff', '--name-only', b['head'], head).splitlines()) == set(paths),
    'artifacts_unchanged': all(digest(p) == sha for p, sha in a['artifact_sha256'].items()),
    'splits_queue_user_prompt_unchanged': all(digest(p) == b['sha256'][p] for p in ['outputs/splits.json', '.codex-orchestrator/queue.json', 'research/lifemate/codex-cli-resume-prompt.md']),
}
committed_journal = [json.loads(line) for line in git('show', head + ':research/lifemate/experiments.jsonl').splitlines()]
checks['exactly_one_final_record_committed'] = sum(r['id'] == 'P4-train-ASR-01' for r in committed_journal) == 1
checks['launch_record_preserved'] = sum(r['id'] == 'P4-train-ASR-01-launch-01' for r in committed_journal) == 1
assert all(checks.values()), [k for k, v in checks.items() if not v]
pre_path = E / 'precommit-acceptance.json'
assert not pre_path.exists()
atomic_write(pre_path, pre)
final = {
    'task': 'T009', 'status': 'DONE', 'checked_at': at, 'passed': True, 'checks': checks,
    'completion_checks': 29, 'precommit_checks': 18, 'final_checks': len(checks),
    'criteria': {'transcripts_for_1080_sources_3516_audio_with_hashes': True, 'aggregate_report_committed_journal_appended': True, 'commit_pushed': True},
    'source_samples': 1080, 'audio_files': 3516, 'report': paths[2], 'commit': head, 'remote_head': remote, 'pushed_at': at,
    'tests': {'unittest': 228, 'skipped': 0, 'ruff_check': 'pass', 'ruff_format': 'pass'},
    'dev_b_uses': 2, 'validation_uses': 0, 'heldout_uses_added': 0, 'g3_passed': False, 'model_job_launched_this_task': False,
}
atomic_write(E / 'acceptance.json', final)
def finish(s):
    assert s['dev_b_uses'] == 2 and s['validation_uses'] == 0 and s['t009_verification']['report'] == paths[2]
    s['t009_verification'].update(status='DONE', checked_at=at, commit=head, remote_head=remote, pushed_at=at, acceptance_complete=True, completion_aggregate_pending=False, final_evidence=str(E / 'acceptance.json'))
    s['p4_preparation']['train_asr_result_commit'] = head
    s['last_checkpoint_commit'] = head
    return s
update_state('outputs/autopilot-state.json', finish)
h = f'''# T009 — DONE
- Full train ASR complete:1080/1080 sources,3516/3516 ordered nonempty transcripts;1026 train+54 train-heldout.
- Commit {head}; pushed and remote head verified at {at}.
- Aggregate research/lifemate/p4-train-asr-completion-01.json; final journal id P4-train-ASR-01 appended exactly once.
- Launch report/journal and launch commit17712f339131b91f23fa17714a1d960607f1a179 preserved.
- Supervisor62063/worker62064 started2026-11-02T21:02:22+07:00, exited0 at21:13:58 VN; both PIDs absent.
- No model job launched or rerun in this completion task; model slot free at check.
- Worker log outputs/logs/p4-train-asr-01-worker.log; supervisor same prefix-supervisor.log; inspect tail -n5 only.
- Artifacts outputs/p4-train-asr-01/checkpoint.json,transcripts.json,report.json unchanged and gitignored.
- 29 integrity checks:3516 audio/10 model/15 source hashes equal launch/checkpoint/report/current; all sources covered.
- Transcript mapping equals checkpoint; no missing/duplicate/empty audio records; original-train membership verified.
- Source bytes match dd6b571; worker report commit17712f3 is a reporting HEAD,not a source change.
- ASR657.932s,supervisor695.933s,one model load0.806s; offline preparation only,not live/CUDA/model-quality evidence.
- ASR source lock released after full verification; do not rerun completed ASR under changed provenance.
- 228 full unittest PASS/no skips; Ruff lint+format106 PASS; source/config/tests unchanged by result commit.
- Evidence .codex-orchestrator/verification/T009-final-01/acceptance.json and acceptance.log; commands.txt records checks.
- Read completion-audit.json; audit_completion.py pre-journal check is intentionally not repeatable after append.
- Receipt logs:completion-audit.log,unittest.log,ruff-check.log,ruff-format.log,precommit.log,commit.log,push.log,remote.log.
- State and project HANDOFF updated atomically; project HANDOFF125 lines; working tree clean.
- Dev-B2/6,validation0/2;splits and READ-ONLY queue.json unchanged; no held-out use.
- Diagnostic deviation recorded:initial schema inspection printed train mapping; no tuning/raw committed artifacts.
- G3 remains pending; existing T010 owns slot audit,ASR augmentation,final export/leakage/token audit and best rendering.
- No followups,subagents,timers,schedulers or automations created.
'''
assert len(h.splitlines()) <= 40
atomic_text('.codex-orchestrator/handoffs/T009.md', h)
result = {
    'status': 'DONE',
    'summary': f'ASR complete and verified for all 1080 original-train sources / 3516 audio files, with full provenance hashes. Aggregate report and exactly one final journal record committed and pushed as {head}. 228 unittest and Ruff lint/format passed; G3 remains pending with T010.',
    'evidence': [str(E / name) for name in ['acceptance.json', 'completion-audit.json', 'unittest.log', 'ruff-check.log', 'ruff-format.log', 'commands.txt', 'commit.log', 'push.log', 'remote.log']] + [paths[2], 'research/lifemate/experiments.jsonl: P4-train-ASR-01', head],
    'recheck_after_s': 1800, 'followups': [],
}
atomic_write('.codex-orchestrator/results/T009.json', result)
with (E / 'commands.txt').open('a') as f:
    f.write('git add ' + ' '.join(paths) + '\n')
    f.write('git diff --cached --check\n')
    f.write("git commit -m 'Verify full train ASR completion and provenance' > .codex-orchestrator/verification/T009-final-01/commit.log 2>&1\n")
    f.write('git push origin HEAD:refs/heads/codex/lifemate-autopilot > .codex-orchestrator/verification/T009-final-01/push.log 2>&1\n')
    f.write('git ls-remote --heads origin refs/heads/codex/lifemate-autopilot > .codex-orchestrator/verification/T009-final-01/remote.log 2>&1\n')
    f.write('Commit/push/remote commands exited0; remote HEAD matches local result commit.\n')
    f.write('.venv-full/bin/python .codex-orchestrator/verification/T009-final-01/finalize_receipt.py > .codex-orchestrator/verification/T009-final-01/acceptance.log 2>&1\n')
print(json.dumps(final, ensure_ascii=False))
print('RESULT', read('.codex-orchestrator/results/T009.json')['status'], 'HANDOFF_LINES', len(h.splitlines()))
print('POST_SAVE_GIT_CLEAN', not bool(git('status', '--porcelain')))
