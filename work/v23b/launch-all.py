"""Launch the prepared B4 all-train job at its authorized Saturday time."""
import argparse
import json
import time
from pathlib import Path
from kaggle_common import authenticate, load, sha, atomic_json, share, launch, metadata, locked, BUS, now
from v22_asr_followup import validate
from v22_asr_sanity import MANIFEST

p = argparse.ArgumentParser()
p.add_argument('--account', choices=['acc18', 'acc19', 'acc20'], required=True)
p.add_argument('--augmentation', action='store_true')
args = p.parse_args()
assert '2026-11-14T07:05:00+07:00' <= now().isoformat() < '2026-11-15T18:00:00+07:00'
assert not (BUS/('v23B-B7.done' if args.augmentation else 'v23B-B4.done')).exists()
JOB = 'v23b-asr-all-wpm-aug-01' if args.augmentation else 'v23b-asr-all-wpm-01'
job = Path('kaggle/jobs')/JOB
pre = load(job/'preflight.json')
assert pre['authorization'] == 'USER-APPROVED v23-B' and pre['cpu_preflight_pass']
assert pre['all_train_clips'] == 5036 and pre['public_or_private_test_used_for_training'] is False
assert sha(job/'kernel/notebook.ipynb') == pre['notebook_sha256']
validate(pre['recipe'], 'final', pre['hard_wall_seconds'])
assert bool(pre['recipe'].get('augmentation_profile')) == args.augmentation
selected_augmented = load(BUS/'B2A.json')['asr_final'].get('variant') == 'C1b augmentation'
assert selected_augmented == args.augmentation, 'Use the currently adopted augmented or plain B4 recipe'
api, owner = authenticate(args.account)
source = pre['source_dataset']
out = Path('outputs/kaggle')/JOB/'launch';out.mkdir(parents=True, exist_ok=True)
with api.build_kaggle_client() as client:
    assert metadata(client, {'kind':'datasets','ref':source})['isPrivate']
api.dataset_download_file(source, 'asr-source-receipt.json', path=out/'source-read', quiet=True, unzip=True)
assert sha(out/'source-read/asr-source-receipt.json') == pre['source_sha256']
extra = owner+'/'+JOB+'-sanity'
atomic_json(job/'input/dataset-metadata.json', {'id':extra,'title':'ZAIC26 all-train ASR post-fit public20 sanity','licenses':[{'name':'other'}]})
if not (out/'dataset-create.json').exists():
    assert not (out/'dataset-attempt.json').exists(), 'Reconcile prior creation without reupload'
    atomic_json(out/'dataset-attempt.json', {'time':now().isoformat()})
    created = api.dataset_create_new(str(job/'input'), public=False, quiet=True,
                                    convert_to_csv=False, dir_mode='zip').to_dict()
    atomic_json(out/'dataset-create.json', created)
    assert not created.get('error')
for _ in range(60):
    try:
        ready = json.loads(api.dataset_status(extra, format='json'))['status'] == 'ready'
    except Exception as exc:
        if getattr(getattr(exc,'response',None),'status_code',None) != 403:
            raise
        ready = False
    if ready:
        break
    time.sleep(2)
else:
    raise RuntimeError('Public sanity input still processing; preserve existing creation')
share(api, owner, 'datasets', extra, out/'input-privacy.json')
listing = api.dataset_list_files(extra, page_size=100).to_dict()
assert not listing.get('nextPageToken')
files = listing['datasetFiles']
assert sum(f['name'].endswith('.wav') for f in files) == 20
manifest = [f['name'] for f in files if f['name'].endswith(MANIFEST)]
assert len(manifest) == 1 and len(files) == 21
atomic_json(out/'input-file-list.json', listing)
with locked(BUS/'B-NOW.md'):
    path=BUS/'B-NOW.md';lines=path.read_text().splitlines()
    assert sum(line.startswith('B4:') for line in lines) == 1, 'Require the current B4 handoff row'
    lines=[f'B4: INTENT {JOB} {args.account}; original W-PM all5036;selected {pre["recipe"]["epochs"]} epochs;6h hard wall.' if line.startswith('B4:') else line for line in lines]
    lines[-1]='Updated: '+now().isoformat();path.write_text('\n'.join(lines)+'\n')
actual = launch(args.account, JOB, api, owner, gpu=True, kernels=[], datasets=[source, extra],
                seconds=21600, note='B4 original-pretrained W-PM;all5036 train clips;fixed public-selected4 or4+2 epochs;oneGPU/process;public20 only after fit;private/group shared;no packaging.')
with locked(BUS/'B2A.json'):
    data=load(BUS/'B2A.json');data['asr_aug_candidate' if args.augmentation else 'asr_all_candidate']={
        'status':'RUNNING','job':JOB,'account':args.account,'kernel_slug':actual,
        'time':now().isoformat(),'recipe':pre['recipe'],'train_clips':5036,
        'public_audio_used_for_training':False,'asr_final_changed':False,'augmentation':args.augmentation}
    data['updated']=now().isoformat();atomic_json(BUS/'B2A.json',data)
with locked(BUS/'B-NOW.md'):
    path=BUS/'B-NOW.md';lines=path.read_text().splitlines()
    assert sum(line.startswith('B4:') for line in lines) == 1, 'Require the current B4 handoff row'
    lines=[f'B4: RUNNING {JOB} {args.account};collect metadata only;public20 sanity then private dataset export and full public.' if line.startswith('B4:') else line for line in lines]
    lines[-1]='Updated: '+now().isoformat();path.write_text('\n'.join(lines)+'\n')
