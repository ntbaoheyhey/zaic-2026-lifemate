"""Preserve original ASR2 training and export source without model tensors."""
import datetime
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from lifemate.run_io import atomic_json
from v22_release_reproduction import hashes, relative

load = lambda p: json.loads(Path(p).read_text())
def sha(p):
    with Path(p).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()

root = Path('outputs/handoff/v22/training-reproduction-B')
assert not root.exists(), 'Never replace an original training snapshot'
remote = load('work/v22b/asr-reproduction-remote.json')
export = load('models/v7-b-asr2-fp16-01/run.json')
native = Path('models/hf-qwen3-asr-native-v4-02/download-manifest.json')
assert sha(native) == export['local_equivalent_base_manifest_sha256']
base_pin = load(native)
base_resource = {
    'url': 'https://huggingface.co/Qwen/Qwen3-ASR-0.6B/tree/' + export['base_revision'],
    'revision': export['base_revision'],
    'instructions': 'Download this exact upstream revision; the original notebook converts tensor names without changing payload bytes. The original native-conversion manifest is retained as export evidence.',
    'files_sha256': {k:v for k,v in base_pin['source_sha256'].items() if k != 'download-manifest.json'},
}
stages = []
def copy(stage, source, name):
    relative(name)
    target = root/'stages'/stage['id']/name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    stage['source_files_sha256'][name] = sha(target)

for i, item in enumerate(remote):
    job = item['job']
    folder = Path('outputs/kaggle')/job
    payload = folder/'payload'
    manifest = load(payload/'bundle-manifest.json')
    run = load(folder/'results/asr-lora-result/run.json')
    config = load(payload/'training-config.json')
    assert sha(payload/'bundle-manifest.json') == item['verified_manifest_sha256']
    assert item['metadata']['isPrivate'] and item['metadata']['currentVersionNumber'] == 1
    assert sha(payload/'scripts/train_asr_lora_cuda.py') == run['provenance']['trainer_sha256']
    assert config == run['provenance']['config']
    checkpoint = 'checkpoint-5' if i == 0 else 'checkpoint-792'
    ck = folder/'results/asr-lora-result'/checkpoint
    output_hashes = {}
    for p in ck.iterdir():
        name = p.name.removesuffix('.DELETED.json')
        output_hashes['asr-lora-result/'+checkpoint+'/'+name] = load(p)['sha256'] if p.name.endswith('.DELETED.json') else sha(p)
    stage = {
        'id': job, 'component': 'asr', 'seed': config['seed'],
        'description': 'Original ASR2 five-update smoke from the pretrained base.' if i == 0 else 'Resume the exact five-update checkpoint and optimizer/RNG state; complete two epochs and retain checkpoint-792.',
        'depends_on': [] if i == 0 else [remote[0]['job']],
        'source_files_sha256': {}, 'output_files_sha256': output_hashes,
        'commands': [['python', '-c', "import json,os; n=json.load(open('notebook.ipynb')); os.chdir('/kaggle/working'); exec(''.join(''.join(c['source']) for c in n['cells'] if c['cell_type']=='code'))"]],
        'working_directory_requirement': 'Original notebook computes input and temp from its working directory. Run inside a fresh Kaggle session; the portable replay changes to /kaggle/working after opening this source snapshot.',
        'environment': {}, 'packages': run['provenance']['packages'],
        'observed_torch': run['provenance']['torch'],
        'resources': [{
            'url': 'https://www.kaggle.com/datasets/'+item['dataset']+'/versions/1',
            'revision': '1',
            'instructions': 'Mount this private input under /kaggle/input in a clean notebook session. It contains original train audio/transcripts and all files listed by the pinned bundle manifest. For the continuation, verify that resume-checkpoint matches the preceding stage output. The notebook verifies every input file before training.',
            'files_sha256': {'payload/bundle-manifest.json': item['verified_manifest_sha256'], **{'payload/'+k:v for k,v in manifest['files_sha256'].items()}},
        }, base_resource],
        'runtime_argv_evidence': 'Exact original notebook cells construct the recorded training invocation; portable replay executes those cells unchanged.',
    }
    for name, value in manifest['files_sha256'].items():
        if name.startswith(('scripts/', 'src/')) or name in {'training-config.json','models.json','requirements.txt'}:
            assert sha(payload/name) == value
            copy(stage, payload/name, 'payload/'+name)
    copy(stage, payload/'bundle-manifest.json', 'payload/bundle-manifest.json')
    copy(stage, folder/'kernel/notebook.ipynb', 'notebook.ipynb')
    copy(stage, folder/'results/asr-lora-result/run.json', 'evidence/run.json')
    copy(stage, folder/'results/asr-lora-result/summary.json', 'evidence/summary.json')
    req = folder/'results/requirements-measured.txt'
    if req.exists(): copy(stage, req, 'evidence/requirements-measured.txt')
    hashes(stage['source_files_sha256']); hashes(stage['output_files_sha256'])
    stages.append(stage)

resumed = load('outputs/kaggle/v7-b-asr2-epoch-01/payload/bundle-manifest.json')['files_sha256']
for name, value in stages[0]['output_files_sha256'].items():
    rel = name.split('/checkpoint-5/',1)[1]
    assert resumed['resume-checkpoint/'+rel] == value
for name, value in export['selected_checkpoint_sha256'].items():
    assert stages[1]['output_files_sha256']['asr-lora-result/checkpoint-792/'+name] == value

stage = {
    'id':'v7-b-asr2-export-fp16-01', 'component':'asr', 'seed':2026,
    'description':'Original CPU merge of all 196 LoRA layers, using the selected checkpoint-792. Preserve greedy generation and left-padded tokenizer metadata. Portable paths replace the original local paths; original exporter and converter bytes are unchanged.',
    'depends_on':[stages[1]['id']], 'source_files_sha256':{},
    'output_files_sha256':{'asr-final/'+k:v for k,v in export['files_sha256'].items()},
    'environment':{'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1'},
    'resources':[base_resource],
    'commands':[
        ['python','payload/scripts/prepare_asr_hf.py','--source','original-asr','--output','native-asr','--registry','payload/models.json'],
        ['python','scripts/export_completed_asr_lora.py','--base','native-asr','--result','asr-lora-result','--training-payload','payload','--output','asr-final','--registry','payload/models.json'],
    ],
    'setup_instructions':'Download only the upstream files listed in the resource hashes into original-asr, and copy evidence/original-download-manifest.json there as download-manifest.json. Place the completed asr-lora-result from the preceding stage beside this stage. The commands reconstruct the temporary native base with the original converter before the original CPU export; no Kaggle temp directory is assumed to survive. Compare expected adapter and output tensor hashes. Historical processor/config bytes are retained in inference-metadata for the frozen package.',
    'runtime_argv_evidence':'Portable equivalent of the original exporter CLI; original machine-specific argv and export pip-freeze were not separately retained. Exporter hash is confirmed by the run receipt and commit35b922a745e7c39399c93cf18024aa6f696f8fe5.',
    'environment_limit':'Original export pip-freeze was not separately retained. Training environment is measured above; the original CPU exporter and exact output tensors and processor/config files are hash-verified.',
}
source = Path('scripts/export_completed_asr_lora.py')
assert sha(source) == export['exporter_sha256']
copy(stage, source, 'scripts/export_completed_asr_lora.py')
payload=Path('outputs/kaggle/v7-b-asr2-epoch-01/payload')
for name in ('scripts/prepare_asr_hf.py','scripts/count_model_tensors.py','scripts/train_asr_lora_cuda.py','models.json','training-data/manifest.json'):
    copy(stage,payload/name,'payload/'+name)
assert sha(payload/'scripts/prepare_asr_hf.py')==export['native_converter_sha256']
copy(stage,Path('models/hf-qwen3-asr-original/download-manifest.json'),'evidence/original-download-manifest.json')
copy(stage, native, 'evidence/native-base-manifest.json')
copy(stage, Path('models/v7-b-asr2-fp16-01/run.json'), 'evidence/export-run.json')
for name,value in export['files_sha256'].items():
    p=Path('models/v7-b-asr2-fp16-01')/name
    assert sha(p)==value
    if not name.endswith('.safetensors'):copy(stage,p,'inference-metadata/'+name)
hashes(stage['source_files_sha256']);hashes(stage['output_files_sha256'])
stages.append(stage)
for stage in stages:
    for name,value in stage['source_files_sha256'].items():
        p=root/'stages'/stage['id']/name
        assert sha(p)==value and b'KGAT_' not in p.read_bytes()
result={
    'format':'v22-asr-reproduction-fragment', 'status':'ORIGINAL_SOURCE_AND_RESOURCE_PINS_VERIFIED',
    'time':datetime.datetime.now().astimezone().isoformat(), 'asr':'ASR2',
    'training_data_policy':'train-only','inference_files_sha256':export['files_sha256'],
    'stages':stages,'weights_downloaded':False,'raw_training_rows_embedded':False,
    'source_bytes':sum(p.stat().st_size for p in (root/'stages').rglob('*') if p.is_file()),
    'note':'Combine with the selected LLM fragment and merged-export bindings at B7. Original ASR2 two-stage training, exact resume dependency and CPU export are preserved. Export environment limitation is explicit; no new training or model inference was performed.',
}
atomic_json(root/'asr-fragment.json',result)
print(json.dumps({k:v for k,v in result.items() if k not in {'stages','inference_files_sha256'}}))
