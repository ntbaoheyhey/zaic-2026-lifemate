"""Publish reviewed all-clips ASR weights as a private dataset via scoped uploads."""
import argparse
import json
from pathlib import Path

from kaggle_common import BUS, authenticate, atomic_json, launch, load, locked, metadata, now, sha
from v22_asr_publish_prepare import allocate, notebook, reviewed_export

parser = argparse.ArgumentParser()
parser.add_argument('--job', choices=['v23b-asr-all-wpm-01','v23b-asr-all-wpm-aug-01']+[f'v23b-wpl-all-export-{i:02d}' for i in (1,2,3)], required=True)
parser.add_argument('--account', choices=['acc18','acc19','acc20'], required=True)
args = parser.parse_args()
assert now().isoformat() < '2026-11-15T18:00:00+07:00'
source = load(BUS/(args.job+'-collected.json'))
review_path = BUS/(args.job+'-sanity-review.json')
review = load(review_path)
export_path = Path(source['export_receipt'])
sanity_path = Path(source['public20_sanity'])
assert review['job'] == args.job and review['vietnamese_review_passed'] is True
assert review['decode_time_unchanged'] is True
assert review['sanity_sha256'] == sha(sanity_path)
assert review['transcripts_sha256'] == sha(source['public20_transcripts'])
assert review['export_sha256'] == sha(export_path) == source['export_receipt_sha256']
export = reviewed_export(export_path,sanity_path,True)
jobid = args.job.rsplit('-',1)[0]+'-publish-'+args.job.rsplit('-',1)[1]
job = Path('kaggle/jobs')/jobid
out = Path('outputs/kaggle')/jobid
assert not (out/'launch/push-attempt.json').exists(), 'Reconcile the existing publication; do not relaunch'
api, owner = authenticate(args.account)
with api.build_kaggle_client() as client:
    assert metadata(client,{'kind':'kernels','ref':source['kernel_slug']})['isPrivate']
out.mkdir(parents=True,exist_ok=True)
plan = allocate(api,export_path,sanity_path,out/'upload-slots.private.json',vietnamese_review_passed=True)
kernel = job/'kernel';kernel.mkdir(parents=True,exist_ok=True)
worker = Path('scripts/v22_asr_publish.py')
atomic_json(kernel/'notebook.ipynb',notebook(worker.read_bytes(),plan))
(kernel/'notebook.ipynb').chmod(0o600)
atomic_json(job/'cpu-preflight.json',{'passed':True,'purpose':'Private ASR dataset; no release packaging',
    'source_job':args.job,'review_sha256':sha(review_path),'export_sha256':sha(export_path),
    'worker_sha256':sha(worker),'notebook_sha256':sha(kernel/'notebook.ipynb'),
    'local_weights':False,'api_credentials_in_worker':False})
with locked(BUS/'B-NOW.md'):
    p=BUS/'B-NOW.md';lines=p.read_text().splitlines()
    lines=[f'{"B8" if args.job.startswith("v23b-wpl-all-export-") else "B4"}: public20 sanity reviewed;intent {jobid} on {args.account};private CPU transfer;no local weights.' if x.startswith('B8' if args.job.startswith('v23b-wpl-all-export-') else 'B4') else x for x in lines]
    lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
launch(args.account,jobid,api,owner,gpu=False,kernels=[source['kernel_slug']],datasets=[],seconds=1800,
       note='Reviewed all5036 ASR export to scoped private dataset upload slots; CPU only; credentials stay on Mac; no release artifacts.')
print(json.dumps({'job':jobid,'status':'PRIVATE_CPU_UPLOAD_RUNNING','source_job':args.job}))
