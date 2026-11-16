"""Prepare distinct S2 CPU3/export/archive/C4 operations without executing them."""
import hashlib
import json
from datetime import datetime
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
work = repo / 'work/v27'
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
mapping = [
    ('s3-vm-v279.py', 's2-vm-v279.py'),
    ('s3-cpu3-v279m.py', 's2-cpu3-v279.py'),
    ('s3-smoke-driver-v279m.py', 's2-smoke-driver-v279.py'),
    ('checker/s3-cpu3-v279.py', 'checker/s2-cpu3-v279.py'),
    ('export-s3-v279m.py', 'export-s2-v279.py'),
    ('checker/s3-tar-scan-v279.py', 'checker/s2-tar-scan-v279.py'),
    ('checker/s3-k3-import-v279.py', 'checker/s2-k3-import-v279.py'),
    ('checker/s3-static-v279.py', 'checker/s2-static-v279.py'),
    ('checker/s3-content-v279.py', 'checker/s2-content-v279.py'),
    ('checker/s3-final-v279r.py', 'checker/s2-final-v279.py'),
]
common = [
    ('outputs/release/v27-s3', 'outputs/release/v26-s2-pre'),
    ('v27C-S3', 'v27C-S2'),
    ('context-v278', 'context-v279'), ('final-build-v278', 'final-build-v279'),
    ('seal-v278', 'seal-v279'), ('final-output-contract-v278', 'final-output-contract-v279'),
    ('s3-vm-v279.py', 's2-vm-v279.py'), ('s3-cpu3-v279m.py', 's2-cpu3-v279.py'),
    ('lifemate-v27-s3-cpu3', 'lifemate-v27-s2pre-cpu3'),
    ('zac2026_lifemate_v27_s3', 'zac2026_lifemate_v27_s2pre'),
    ('S3', 'S2'),
]
pending, provenance = {}, []
for source, target in mapping:
    value = (work / source).read_text()
    assert not (work / target).exists(), 'Preserve earlier operation copies'
    applied = []
    for old, new in common:
        if old in value:
            applied.append(old)
            value = value.replace(old, new)
    if source.endswith('s3-vm-v279.py'):
        assert 'real S1 CPU smoke' in value
        value = value.replace('real S1 CPU smoke', 'real S2 CPU smoke')
    if target in ('checker/s2-static-v279.py', 'checker/s2-final-v279.py'):
        assert "and flags['date_table']" in value
        value = value.replace("and flags['date_table']", "and not flags['date_table']")
    if target == 'export-s2-v279.py':
        needle = "assert load(out.parent/'context-v279/release.json')['status']=='sealed'"
        assert needle in value
        value = value.replace(needle, needle + "\ncpu=load(root/'outputs/handoff/v22/C/v27C-S2-cpu3-independent-review.json')\nassert cpu['verdict']=='GO' and cpu['image_id']==image\nassert cpu['release_sha256']==checked['release_sha256']")
    if target == 'checker/s2-final-v279.py':
        changes = [
            ("'dossier': croot / 'v27C-G1d-dossier.json'", "'dossier': croot / 'v27C-S2-context-v279.json'"),
            ("'scores': croot / 'v27C-public-score-bindings.json'", "'scores': croot / 'v27C-S2-scored-reference-v279.json'"),
            ('work/v27/public/v26a-g1d-first-public-01/public.jsonl', 'outputs/public/v26d-f4-public-recovery-03-public.jsonl'),
            ('v26a-g1d-first-public-01', 'v26d-f4-public-recovery-03'),
            ('57.65', '55.62'),
            ('eligible as fallback', 'eligible as the second spare'),
            ("comparison = p50_comparison(read_rows(reference_path, timed=True), p50)",
             "comparison = p50_comparison(read_rows(reference_path, timed=False), p50)"),
            ("assert selection_path in {release / 'qualification-preparation-v278/receipt.json', release / 'qualification-rescue-v279/receipt.json'}",
             "assert selection_path == release / 'qualification-rescue-v279/receipt.json'"),
            ("    image_id = built['image_id']",
             "    image_id = built['image_id']\n    assert records['dossier']['release_sha256'] == sha(release / 'seal-v279/materialized-release-before-seal.json')\n    assert records['dossier']['descriptor_sha256'] == sha(context / 'training_code/reproduction.json')\n    assert records['dossier']['qualified_release_sha256'] == records['parity']['qualified_release_sha256']\n    for path, pin in records['scores']['evidence'].items():\n        assert sha(REPO / path) == pin\n        evidence[path] = pin"),
            ("        job_plan = read(collected.parent / 'launch/plan.local.json')",
             "        checked_job = next(row for row in plan_review['jobs'] if row['job'] == item['job'])\n        assert sha(collected.parent / 'launch/plan.local.json') == item['plan_sha256'] == checked_job['plan_sha256'] == collection['plan_sha256']\n        assert sha(collected.parent / 'launch/kernel/notebook.ipynb') == item['notebook_sha256'] == checked_job['notebook_sha256'] == collection['notebook_sha256']\n        assert sha(collected / 'qualified-release.json') == records['parity']['qualified_release_sha256']\n        job_plan = read(collected.parent / 'launch/plan.local.json')"),
        ]
        for old, new in changes:
            assert old in value, (source, old)
            value = value.replace(old, new)
    assert 'outputs/release/v27-s3' not in value and 'v27C-S3' not in value
    assert 's3-vm-v279.py' not in value and 's3-cpu3-v279m.py' not in value
    compile(value, target, 'exec')
    pending[target] = value
    provenance.append({'source': source, 'source_sha256': sha(work / source), 'target': target,
        'target_sha256': hashlib.sha256(value.encode()).hexdigest(), 'common_changes_applied': applied})
receipt = work / 's2-archive-operations-v279-preparation.json'
assert not receipt.exists()
for target, value in pending.items():
    with (work / target).open('x') as stream:
        stream.write(value)
with receipt.open('x') as stream:
    json.dump({'time': datetime.now().astimezone().isoformat(),
        'status': 'PREPARED_REQUIRE_SEPARATE_REVIEW', 'scripts': provenance,
        'image_approved': False, 'model_loaded': False, 'source_changed': False}, stream, indent=2)
    stream.write('\n')
print('Ten distinct S2 operations compiled; no Docker/model/archive action.')
