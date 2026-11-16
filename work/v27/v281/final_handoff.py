"""Produce/check the selected archive's definitive host documents after18:00."""
import json
import sys
from datetime import datetime
from common import ROOT, HERE, job, load, sha, write, now
from swap_policy import BUS, FREEZE


def facts():
    assert now() >= FREEZE, 'No final handoff before18:00'
    choice_path = HERE / 'model-choice.json'; choice = load(choice_path)
    chosen = load(BUS / 'C/v27C-v281-model-choice.json')
    assert chosen['verdict'] == 'GO' and chosen['separate_checker'] and chosen['choice_sha256'] == sha(choice_path)
    key = choice['candidate']
    fallback_path = BUS / 'C/v27C-v281-hard-fallback.json'
    fallback = load(fallback_path) if fallback_path.exists() else None
    if fallback:
        assert fallback['verdict'] == 'GO' and fallback['separate_checker'] and fallback['previous_candidate'] == key
        assert fallback['A2B_sha256'] == sha(BUS / 'A2B.json')
        key = 'c720'
    if key == 'c720':
        c4path = BUS / 'C/v27C-c720-final-v279.json'
        freeze = fallback or load(BUS / 'C/v27C-final-freeze-v28.json')
        assert freeze['verdict'] == 'GO' and freeze['separate_checker'] and freeze['final_llm'] == 'G1d-c720'
        assert freeze['A2B_sha256'] == sha(BUS / 'A2B.json')
        scorepath = ROOT / 'outputs/public/v28-final/18-c720-final-parity.score.json'
    else:
        assert key in ('s81', 's82', 's83')
        c4path = BUS / 'C' / f'v27C-{key}-final-v279.json'
        freeze = load(BUS / 'C/v27C-v281-swap-freeze.json')
        assert freeze['verdict'] == 'GO' and freeze['separate_checker'] and freeze['candidate'] == key
        assert freeze['A2B_sha256'] == sha(BUS / 'A2B.json')
        scorepath = ROOT / 'outputs/public' / (job(key) + '.score.json')
    c4 = load(c4path)
    assert c4['verdict'] == 'GO' and c4['separate_checker'] and c4['stage'] == 'C4-' + key
    archive = ROOT / c4['archive']
    assert archive.is_file() and not archive.is_symlink() and archive.stat().st_size == c4['bytes']
    score = load(scorepath)
    assert sha(ROOT / score['file']) == score['sha256']
    assert score['public_score'] == c4['public_score']
    state = {k: c4[k] for k in ('archive', 'bytes', 'md5', 'sha256', 'image_id', 'source_commit',
             'P50_identical', 'P50_permitted_prefixes', 'P30_identical', 'P30_verified_deadline_prefixes',
             'P30_unexplained', 'notebook_identical', 'timeouts_at_50s', 'T4_over_27_5s')}
    state.update(candidate=key, public_score=score['public_score'], public_file=score['file'], public_sha256=score['sha256'],
                 C4_sha256=sha(c4path), selection_time=load(BUS / 'A2B.json')['final_selection_at'],
                 model_choice_sha256=sha(choice_path), choice_checker_sha256=sha(BUS / 'C/v27C-v281-model-choice.json'),
                 timing_exception_user_approved=c4['timing_exception_user_approved'],
                 selection_reason='Preserved c720 fallback after the selected swap missed22:00 C4.' if fallback else 'User-directed selection after all fifteen remaining submission jobs ended and were independently raw-reviewed; candidates failing existing full-parity requirements were excluded.')
    return state, choice['scoreboard']


def documents(state, rows):
    exception = 'Explicit user approval for c7204timeouts/66slow; numeric timing gate failed.' if state['candidate'] == 'c720' else 'Numeric timing gate passed for this candidate; no c720 exception transferred.'
    submit = f'''# Selected final LifeMate archive

Model selected at {state['selection_time']}: {state['candidate']}. Exact public score {state['public_score']:.5f}.
{state['selection_reason']}
F5-initialized G1d trajectory, alpha1; W-PL all5036 epoch4; controller453ae9f1 recovery+date cap3, untranslated fallback disabled.
Frozen inference source: {state['source_commit']}.

Archive: `{state['archive']}`
Bytes: {state['bytes']}
MD5: `{state['md5']}`
SHA256: `{state['sha256']}`
Image: `{state['image_id']}`

Upload this archive to Drive with Anyone with the link access; submit that link and the MD5 on the portal.
Use today's sole Docker solution test for this selected final image. The user performs upload/submission.
Portal deadline:16November2026at23:59VN. Upload/test/result remain unreported.

Public file: `{state['public_file']}`, SHA256 `{state['public_sha256']}`.
P50: {state['P50_identical']}/634 exact plus{state['P50_permitted_prefixes']} verified hard-timeout prefixes.
P30: {state['P30_identical']} exact plus{state['P30_verified_deadline_prefixes']} verified deadline prefixes;{state['P30_unexplained']} unexplained.
Notebook:{state['notebook_identical']}/317. Timeouts@50:{state['timeouts_at_50s']}; T4 samples>27.5seconds:{state['T4_over_27_5s']}.
{exception}
K1–K5/K5b, real CPU3, two K3 checks of the same MD5 and independent C4:PASS.

No RTX5090 execution/latency, private score or separate production30-second public score was measured.
CPU emulation smoke establishes functionality under its extended diagnostic watchdog, not30-second speed.
The runtime permits three worker restarts. W2 observed0hard kills/0restarts in8P30runs/2536executions across S2/S3/c720, with repeated panels.
This is observed evidence, not a guarantee against future worker failure.
'''
    historical = (HERE / 'candidate-document-history/2.md').read_text()
    # Preserve the earlier detailed historical results as an explicitly dated appendix.
    historical = historical[historical.index('## Why S3 failed'):]
    table = ['| Candidate | Exact public score | Timing @50 / T4>27.5s | Swap status |', '|---|---:|---|---|']
    for row in rows:
        if row['status'] == 'NO_REPORTED_SCORE':
            table.append(f"| {row['candidate']} | unreported | pending | no scored qualification |")
        else:
            status = 'qualified by score and independent full parity' if row.get('final_eligible') else ('full-parity NO-GO' if row['eligible'] else 'does not meet public score/timing/cutoff bar')
            table.append(f"| {row['candidate']} | {row['score']:.5f} | {row['timeouts_at_50s']} / {row['T4_over_27_5s']} | {status} |")
    summary = (submit + '\n## W4b model selection\n\n' + '\n'.join(table) + '\n\n'
               + (BUS / 'PUBLIC-BUDGET.md').read_text().splitlines()[0] + '\n'
               + '\n## Historical measurements through13:57 (dated appendix)\n\n' + historical)
    return submit, summary


def run(checker=False):
    state, rows = facts()
    submit, summary = documents(state, rows)
    out = HERE / 'final-handoff'; target = ROOT / state['archive']
    paths = [target.parent / 'FINAL-SUBMIT-v281.md', ROOT / 'research/lifemate/v28-final-summary.md']
    if not checker:
        assert not out.exists(); out.mkdir()
        (out / 'prior-v28-final-summary.md').write_bytes(paths[1].read_bytes())
        with paths[0].open('x') as stream: stream.write(submit)
        paths[1].write_text(summary)
        write(out / 'produced.json', {'time': now().isoformat(), 'status': 'AWAIT_CHECKER', 'facts': state,
              'documents': {str(p.relative_to(ROOT)): sha(p) for p in paths}, 'archive_repacked': False})
    else:
        produced = load(out / 'produced.json')
        assert produced['facts'] == state
        for path, content in zip(paths, (submit, summary), strict=True):
            assert path.read_text() == content and sha(path) == produced['documents'][str(path.relative_to(ROOT))]
        for field in ('md5', 'sha256', 'public_sha256'):
            assert state[field] in submit
        assert 'Upload/test/result remain unreported.' in submit
        write(BUS / 'C/v27C-v281-final-handoff.json', {'time': now().isoformat(), 'verdict': 'GO',
              'separate_checker': True, 'facts': state, 'documents': produced['documents'],
              'archive_repacked': False, 'user_upload_or_portal_action_inferred': False})
    print(json.dumps({'verdict': 'GO' if checker else 'AWAIT_CHECKER', 'candidate': state['candidate'],
                      'archive': state['archive'], 'md5': state['md5'], 'bytes': state['bytes']}))


if __name__ == '__main__':
    run('--checker' in sys.argv)
