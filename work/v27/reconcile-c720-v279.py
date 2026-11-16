"""Reconcile A-owned state from actual checked c720 results, without selection."""
import json
import shutil
from datetime import datetime
from zoneinfo import ZoneInfo

from c720_export_contract_v279 import BASE, BUS, LOCAL, ROOT, evidence, load, sha

stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
export, terminal, pins = evidence()
proofs = {}
for kind in ('intake', 'source', 'dossier', 'parity-plans'):
    p = BUS / f'C/v27C-c720-{kind}-v279.json'
    check = load(p)
    assert check['verdict'] == 'GO' and check['separate_checker']
    proofs[kind] = {'path': str(p.relative_to(ROOT)), 'sha256': sha(p)}
assert load(ROOT / proofs['dossier']['path'])['complete_attachable']
prep = load(BASE / 'qualification-v279/receipt.json')
launches = []
for row in prep['jobs']:
    p = BUS / f'C/v27C-{row["job"]}-launch-v279.json'
    check = load(p)
    assert check['verdict'] == 'GO' and check['separate_checker']
    launches.append({'job': row['job'], 'account': row['account'], 'checker': str(p.relative_to(ROOT)), 'sha256': sha(p)})
cleanup_path = ROOT / 'work/v27/c720-approved-tar-cleanup-v279/result-check.json'
assert load(cleanup_path)['verdict'] == 'GO'
assert not (ROOT / 'outputs/release/v24-solution1-c21-013/zac2026_lifemate_v24_s1.tar.gz').exists()
assert not (ROOT / 'outputs/release/v27-s1b/zac2026_lifemate_v27_s1b.tar.gz').exists()
local_check = BUS / 'C/v27C-c720-local-weights-v279.json'
local_go = local_check.exists() and load(local_check)['verdict'] == 'GO'
context_path = BUS / 'C/v27C-c720-context-v279.json'
context_go = context_path.exists() and load(context_path)['verdict'] == 'GO'
if context_go:
    assert sha(BASE / 'context-v279/release.json') == load(context_path)['release_sha256'], 'Use a post-seal recorder once the context is sealed'
for kind in ('completion-preparation', 'build-preparation', 'finishing-preparation', 'scored-reference'):
    path = BUS / f'C/v27C-c720-{kind}-v279.json'
    if path.exists():
        checked = load(path)
        assert checked['verdict'] == 'GO' and checked['separate_checker']
        proofs[kind] = {'path': str(path.relative_to(ROOT)), 'sha256': sha(path)}
record = {'time': stamp.isoformat(), 'candidate_job': 'v27lb-g1d-c720-public-01',
    'public_score': 58.33, 'public_sha256': pins['public_sha256'],
    'checkpoint': 'v26a-g1d-final-01/fit/checkpoints/c00000720',
    'stage': 'C720_EXPORT_DOSSIER_LAUNCH_GO_LOCAL_TENSOR_' + ('GO' if local_go else 'PENDING'),
    'export_status_reported_by_B': 'GO', 'export_pins': pins, 'proofs': proofs,
    'qualification_launches': launches, 'download_started': (LOCAL / 'started.json').exists(),
    'models_downloaded': (LOCAL / 'collection.json').exists(), 'local_tensor_GO': local_go,
    'materialized_context_GO': context_go,
    'parity_approved': False, 'image_approved': False, 'final_llm_selected': False,
    'storage_exception': {'completed': True, 'checker': str(cleanup_path.relative_to(ROOT)), 'sha256': sha(cleanup_path),
        'deleted_tar_count': 2, 'remaining_archives_and_images_protected': True},
    'next': 'Finish local transfer and independent tensors; collect fixed five jobs at terminal, raw/full parity; checked clone context, seal/build and K1-K5/K5b/CPU3/C4.'}
if local_go:
    record['proofs']['local-weights'] = {'path': str(local_check.relative_to(ROOT)), 'sha256': sha(local_check)}
if context_go:
    record['stage'] = 'C720_CONTEXT_GO_FIXED_GPU_QUALIFICATION_RUNNING'
    record['proofs']['context'] = {'path': str(context_path.relative_to(ROOT)), 'sha256': sha(context_path)}
    record['next'] = 'Collect fixed five jobs at terminal using checked c720 tools, raw/full parity; then seal/build, K1-K5/K5b, CPU3 and C4. See work/v27/README-c720-v279.md. No repeated launch/download.'
for name in ('A2B.json', 'A2LB.json'):
    path = BUS / name
    doc = load(path)
    assert not doc.get('final_llm')
    doc.update(time=stamp.isoformat(), rolling_candidate=record)
    if 'storage_exception' in doc:
        doc['storage_exception'].update(time=stamp.isoformat(),
            status='USER_APPROVED_EXACT_TWO_TARS_REMOVED_CAPACITY_RECLAIMED',
            free_gib_observed=shutil.disk_usage(ROOT).free / 2**30,
            storage_admission='TRANSFER_ADMITTED_0851; fresh95GiB required before build/export/import',
            blocker=None, handle_release='User closed Claude; PID67408 gone08:50; free128.48GiB08:51',
            B_action='Export GO received; A is downloading and qualifying c720.')
    if name == 'A2LB.json':
        doc['account_loans']['reason'] = 'Five c720 qualifications running on owned A accounts; other capacity reserved for eligible checked leader work. No transfer granted.'
        if 'rolling_export_access_request' in doc:
            doc['rolling_export_access_request'].update(status='SATISFIED',
                outcome='B export metadata GO and scoped grant verified; all20 dependency reads and five launches independently checked. No further B action needed for this request.')
        doc['final_parity_file'] = {'status': 'REQUEST_AFTER_FINAL_SELECTION_AND_SEAL',
            'owner': 'B', 'candidate_job': record['candidate_job'],
            'request': 'After A selects at18:00 and supplies checked sealed-image P50 output, B hands that exact file under its Monday allocation; A hands Docker tars only.'}
    path.write_text(json.dumps(doc, indent=2) + '\n')
lines = (BUS / 'V27-NOW.md').read_text().splitlines()
lines[0] = stamp.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
replacements = {
    'LANES ownership verified;': 'LANES ownership verified; A accounts only. c720 export/dossier/five launches independently GO; local tensor GO=' + str(local_go) + ', context GO=' + str(context_go) + '; full parity and image gates remain.',
    'Historical default57.65': 'Historical default57.65 G1d-first c360/S3 remains NO-GO. Active c72058.33 stage=' + record['stage'] + '; final_llm unset until18:00.',
    'Next: complete c720': 'Next: ' + record['next'],
    'Finish local transfer': 'Next: ' + record['next'],
    'Next: Finish local transfer': 'Next: ' + record['next'],
    'Latest heartbeat evidence:': 'Latest job state is the timestamped owned-account table below. Five fixed c720 jobs were launched once; S3 remains NO-GO and S2 spare remains already handed/C4 GO.',
    'Rolling candidate c720:': 'Rolling candidate c720: public58.33,0timeout50/62slowT4; export GO3ac25655; complete dossier GO14stages/2395source files; five launches GO. Local tensor GO=' + str(local_go) + '; context GO=' + str(context_go) + '; no full parity/image approval. Checked completion/build/finishing routes: work/v27/README-c720-v279.md.',
    'Approved storage exception:': 'Approved storage exception COMPLETE: exactly failed S1/S1b tars removed08:34;17 images and S2 preserved, result-check GO. User closed Claude; holder gone08:50, actual free128.48GiB08:51. No further deletion authorized.',
}
for i, line in enumerate(lines):
    for prefix, replacement in replacements.items():
        if line.startswith(prefix):
            lines[i] = replacement
            break
(BUS / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
dest = ROOT / 'work/v27' / ('c720-reconcile-' + stamp.strftime('%Y%m%dT%H%M%S') + '.json')
with dest.open('x') as handle:
    json.dump(record, handle, indent=2)
print(json.dumps({'record': str(dest.relative_to(ROOT)), 'stage': record['stage'], 'disk_free_gib': shutil.disk_usage(ROOT).free / 2**30}))
