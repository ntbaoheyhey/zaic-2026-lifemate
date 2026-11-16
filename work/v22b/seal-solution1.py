"""Bind original A/B training stages and the measured merge to Solution1."""
import datetime
import json
import shutil
import sys
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from lifemate.run_io import atomic_json
from v20_g1_evaluate import verify_files
from v22_release_reproduction import FORMAT, attach, digest, validate
from v22_release_seal import seal

load = lambda p: json.loads(Path(p).read_text())
job = 'v22b-release-cuda20-s1-01'
root = Path('outputs/release/v22-solution1')
context = root/'context'
release = load(context/'release.json')
assert release['status'] == 'qualification'
original = root/'qualified-release.json'
if original.exists():
    assert original.read_bytes() == (context/'release.json').read_bytes()
else:
    shutil.copyfile(context/'release.json', original)
assert not (root/'reproduction-snapshot').exists()
snapshot = root/'reproduction-snapshot'
snapshot.mkdir()
stages = []
for component, filename in [('A','llm-fragment.json'), ('B','asr-fragment.json')]:
    source = Path('outputs/handoff/v22')/('training-reproduction-'+component)
    fragment = load(source/filename)
    for record in fragment['stages']:
        verify_files(source/'stages'/record['id'], record['source_files_sha256'])
        # Tokenizer metadata already ships, hash-pinned, beside the inference model.
        # Reconstruct this original ancillary path without treating a Jinja asset
        # as a training program or changing any qualified inference source bytes.
        template = 'inference-metadata/chat_template.jinja'
        if template in record['source_files_sha256']:
            expected = record['source_files_sha256'].pop(template)
            packaged = 'package/models/asr/chat_template.jinja'
            assert release['models']['asr']['files_sha256']['chat_template.jinja'] == expected
            assert digest(context/packaged) == expected
            record['packaged_metadata'] = {template: {'path': packaged, 'sha256': expected}}
            record['commands'].insert(0, ['python', '-c',
                "from pathlib import Path; import hashlib, shutil; "
                "p=Path('../../../package/models/asr/chat_template.jinja'); "
                "assert hashlib.sha256(p.read_bytes()).hexdigest()=="+repr(expected)+"; "
                "shutil.copyfile(p, 'inference-metadata/chat_template.jinja')"])
            record['setup_instructions'] += (
                ' The first command restores the original chat_template.jinja from the '
                'identical hash-pinned inference metadata already included in this image. '
                'Its original bytes and filename are preserved; no external download is required.'
            )
        target = snapshot/'stages'/record['id']
        for name in record['source_files_sha256']:
            (target/name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source/'stages'/record['id']/name, target/name)
        stages.append(record)
    if component == 'B':
        assert fragment['inference_files_sha256'] == release['models']['asr']['files_sha256']
export_id = job+'-llm-export'
export = snapshot/'stages'/export_id
export.mkdir(parents=True)
for name in release['source_sha256']:
    if name.startswith(('package/scripts/', 'package/src/')) and name.endswith('.py'):
        target = export/Path(name).relative_to('package')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(context/name, target)
jobdir = Path('.worktrees/ship/kaggle/jobs')/job
spec = load(jobdir/'assets/spec.json')
plan = load(jobdir/'plan.local.json')
selection = load('outputs/handoff/v22/A2B.json')['solution1_llm']
assert digest(jobdir/'assets/spec.json') == selection['spec_sha256'] == release['checkpoint_spec_sha256']
settings = {'model':'inputs/base', 'training':'inputs/checkpoint', 'fit_spec':spec, 'destination':'output/llm'}
atomic_json(export/'bake-settings.json', settings)
atomic_json(export/'qualified-plan.json', plan)
base = plan['model']
checkpoint_files = {'input-provenance.json':spec['training_provenance_sha256'], spec['checkpoint_record']:spec['checkpoint_record_sha256']}
checkpoint_files.update({spec['adapter_directory']+'/'+k:v for k,v in spec['adapter_sha256'].items()})
stages.append({
    'id': export_id, 'component':'llm', 'seed':2026,
    'description':'Export the selected C2-c1178 adapter at alpha1 with the original measured FP16 untied I10 merge; this step does not train or use evaluation labels.',
    'depends_on':['v21-c2-seg05'],
    'source_files_sha256':{str(p.relative_to(export)):digest(p) for p in sorted(export.rglob('*')) if p.is_file()},
    'output_files_sha256':{'output/llm/'+k:v for k,v in release['models']['llm']['files_sha256'].items()},
    'commands':[['python','scripts/v22_release_qualify.py','bake','--settings','bake-settings.json']],
    'environment':{'PYTHONPATH':'scripts:src', 'PYTHONHASHSEED':'2026', 'CUDA_VISIBLE_DEVICES':'0', 'HF_HUB_OFFLINE':'1', 'TRANSFORMERS_OFFLINE':'1', 'TOKENIZERS_PARALLELISM':'false'},
    'packages':plan['packages'],
    'setup_instructions':'Install exactly the package versions in qualified-plan.json. Download and hash-check the base into inputs/base. Place the preceding selected training output, including input-provenance.json, fit/training.json and fit/adapter, in inputs/checkpoint. Use one CUDA GPU. The bake entrypoint and source are byte-identical to the passed GPU qualification; only machine-specific input/output paths in bake-settings.json are relocated. Expected inference hashes are recorded below.',
    'working_directory_requirement':'Run from this export stage directory. A clean output/llm directory is required.',
    'resources':[
        {'url':'https://huggingface.co/'+base['base_model']+'/tree/'+base['base_revision'], 'revision':base['base_revision'], 'files_sha256':spec['base_sha256'], 'instructions':'Download the exact listed upstream files into inputs/base; no quantized or newer base substitution.'},
        {'url':'https://www.kaggle.com/code/'+selection['kernel_slug']+'/output', 'revision':'kernel-version-1', 'files_sha256':checkpoint_files, 'instructions':'Private competition-group access. Retrieve notebook version1 and retain the listed relative output paths under inputs/checkpoint; this is the preceding training stage output.'},
    ],
})
manifest = {'format':FORMAT, 'training_data_policy':'train-only', 'inference_files_sha256':{k:release['models'][k]['files_sha256'] for k in ('llm','asr')}, 'stages':stages}
validate(manifest, release)
atomic_json(root/'reproduction.json', manifest)
attached = attach(context, snapshot, manifest)
training_readme = context/'training_code/README.md'
model_counts = {k:release['models'][k]['parameters_conservative'] for k in ('llm','asr')}
overview = f'''## Frozen Solution1 overview

The inference LLM is Qwen/Qwen3-4B-Instruct-2507, adapted with rank64 LoRA,
continued through the six recorded LLM stages to C2-c1178 and merged at alpha1.
The exported untied FP16 model has {model_counts['llm']:,} parameters.
ASR2 is the domain-adapted Qwen3-ASR-0.6B with rank8 decoder LoRA, trained for
two epochs from the five-update checkpoint and merged to FP16;
its conservative parameter count is {model_counts['asr']:,}.
The total is {sum(model_counts.values()):,}, below six billion. Context is limited
to 16,384 tokens. Model revisions, licences and release dates are in ../release.json.

Training inputs are the frozen official-train-derived dialogue/audio data and
the synthetic tool-dialogue variants in the original versioned input datasets
listed below. The original generation/preparation programs, training settings,
source manifests and seeds are retained with those resources and stage snapshots.
No public/private test audio or predictions are training inputs. The continuation
and export stages must use the recorded order and exact inputs, not regenerated
or updated replacements.

Inference batches each sample's history and final audio, transcribes with ASR2,
then runs the I10 tool-calling controller with an exact prefix cache. Each sample
owns one supplied ToolEnv; its actual calls and state hash form the output. The
internal deadline is 27 seconds and a separate watchdog enforces 30 seconds.
Model loading is outside the per-sample clock; inference is entirely offline.

'''
training_readme.write_text(overview+training_readme.read_text())
attached_release=load(context/'release.json')
attached_release['source_sha256']['training_code/README.md']=digest(training_readme)
atomic_json(context/'release.json',attached_release)
sealed = seal(context, original, Path('outputs/kaggle')/job/'collected/parity.json')
result = {'time':datetime.datetime.now().astimezone().isoformat(), 'job':job, 'training_stages':len(stages), 'attached':attached, 'sealed':sealed}
atomic_json(root/'seal-receipt.json', result)
print(json.dumps(result), flush=True)
