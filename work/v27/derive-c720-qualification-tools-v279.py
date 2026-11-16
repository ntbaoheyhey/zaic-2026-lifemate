"""Create candidate-bound copies of established checker and one-shot launcher."""
from pathlib import Path

root = Path(__file__).resolve().parents[2]
def replace(raw, old, new, count=1):
    assert raw.count(old) == count, (old, raw.count(old), count)
    return raw.replace(old, new)
def save(path, raw):
    assert not path.exists()
    path.write_text(raw)

raw = (root / 'work/v27/checker/s3-parity-plans-v278.py').read_text()
raw = raw.replace('S3', 'C720').replace('v27-s3/qualification-preparation-v278', 'v27-g1d-c720/qualification-v279')
raw = replace(raw, "root / 'outputs/kaggle/v27b-g1d-first-merge-01/collected/release/release.json'", "root / '.worktrees/lb/work/v27lb/exports/v27lb-g1d-c720-merge-01/collected/release/release.json'")
old = "assert release['reference_public_sha256'] == 'daef9c3fddc2e085b37c000dc8613ac548b63dd4008f23f28fde99da9be1a5e0'\nscored = load(root / 'outputs/public/v26a-g1d-first-public-01.score.json')\nassert scored['sha256'] == release['reference_public_sha256'] and scored['public_score'] == 57.65"
new = "scored = load(bus / 'LB2A.json')\nassert scored['candidate_job'] == 'v27lb-g1d-c720-public-01' and scored['export_status'] == 'GO'\nassert scored['sha256'] == release['reference_public_sha256'] and scored['public_score'] == 58.33\nassert sha(root / scored['file']) == release['reference_public_sha256']\nexport_check = load(bus / 'C/v27C-v27lb-g1d-c720-merge-01-export-metadata.json')\nassert export_check['verdict'] == 'GO' and export_check['separate_checker']\nassert export_check['release_sha256'] == sha(export_path)"
raw = replace(raw, old, new)
raw = raw.replace("('notebook',0,50,5400)", "('notebook',0,50,10800)")
raw = replace(raw, "f'v27b-s3-{mode}-p{shard}-02'", "f'v27b-c720-{mode}-p{shard}-01'")
raw = replace(raw, 'v27C-C720-parity-plans-v278.json', 'v27C-c720-parity-plans-v279.json')
save(root / 'work/v27/checker/c720-parity-plans-v279.py', raw)

raw = (root / 'work/v27/launch-s3-parity-v278.py').read_text()
raw = raw.replace('S3', 'c720').replace('v27-s3/qualification-preparation-v278', 'v27-g1d-c720/qualification-v279')
raw = raw.replace('v27C-c720-parity-plans-v278.json', 'v27C-c720-parity-plans-v279.json')
raw = raw.replace('s3-dependency-access-v278', 'c720-dependency-access-v279')
raw = raw.replace('2026-11-16T04:00:00+07:00', '2026-11-16T12:30:00+07:00')
raw = replace(raw, "job,account=item['job'],item['account']", "job,account=item['job'],item['account']\nassert account in load(bus/'LANES.json')['lanes']['A']['accounts']")
raw = replace(raw, "    stamp=now()", "    active = [c for c in doc['claims'] if c['job'] in evidence['inventory_gpu_jobs']]\n    assert len(active) == len(evidence['inventory_gpu_jobs'])\n    assert all(c['account'] == account and c['session'] == 'V27' for c in active)\n    physical_reserved = sum(c.get('physical_gpu_hour_cap', 2 * c['gpu_hours_estimate']) for c in active)\n    required = physical_reserved + plan['physical_gpu_hour_cap'] + 1.0\n    assert evidence['gpu_hours_remaining'] >= required\n    evidence['physical_gpu_hours_required_with_reserve'] = required\n    evidence['existing_full_physical_caps_reserved'] = physical_reserved\n    stamp=now()")
raw = replace(raw, "        'gpu_hours_estimate':", "        'physical_gpu_hour_cap':plan['physical_gpu_hour_cap'],'gpu_hours_estimate':")
raw = replace(raw, "'attempt':2", "'attempt':1")
raw = replace(raw, 'USER-APPROVED v27 V7 c720 qualification', 'USER-APPROVED v27.9 sectionT c720 qualification')
save(root / 'work/v27/launch-c720-parity-v279.py', raw)
print('Created c720 checker and one-shot launcher; no launch executed.')
