"""End-to-end CPU preparation fixture; never registers data or launches GPUs."""
import copy,hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
from transformers import AutoTokenizer
from v23_synth_intake import call_only_render
from lifemate.run_io import atomic_json
repo=Path.cwd();bus=repo/'outputs/handoff/v22';pack=bus/'synth/pack-v1';sys.path.insert(0,str(pack))
import synthlib
examples=[json.loads(x) for x in (pack/'examples/teammate-format-5.jsonl').read_text().splitlines()]
tok=AutoTokenizer.from_pretrained(str(repo/'outputs/handoff/v20/qwen3-tokenizer'),local_files_only=True)
rows=[]
for example in examples:
    row=synthlib.render(example);r=call_only_render(row,tok,16384)
    rows.append({**{k:row[k] for k in ['id','parent_id','kind','function_masked']},**{k:r[k] for k in ['input_ids','labels','spans']}})
hold=[]
for i in range(100):
    fixture=copy.deepcopy(examples[i%len(examples)]);fixture['id']=f'invented-hold-fixture-{i:03d}';hold.append(synthlib.render(fixture))
with tempfile.TemporaryDirectory(prefix='lifemate-f4syn-fixture-') as temporary:
    test=Path(temporary);testbus=test/'outputs/handoff/v22';testbus.mkdir(parents=True)
    data=json.loads((bus/'datasets.json').read_text());data['pools']['NOISY_ALL']['training']=str(repo/data['pools']['NOISY_ALL']['training'])
    pins={}
    for name,values in [('training.jsonl',rows),('hold.jsonl',hold)]:
        path=test/name;path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in values));pins[name]=hashlib.sha256(path.read_bytes()).hexdigest()
    data['synth_batches']=[{'batch':'fixture-only','status':'AS1_PASS','private_group_verified':True,'uploaded_bytes_verified':True,'training':'training.jsonl','hold':'hold.jsonl','files_sha256':pins}]
    atomic_json(testbus/'datasets.json',data)
    handoff=json.loads((bus/'B2A.json').read_text());atomic_json(testbus/'B2A.json',handoff);atomic_json(test/'asr.json',handoff['asr_final'])
    shared=test/'shared';shared.mkdir()
    for path in (repo/'work/v22/wpm-eval/shared-assets').glob('*.zlib'):os.link(path,shared/path.name)
    output=test/'v23a-f4syn-fixture'
    command=[str(repo/'.venv/bin/python'),str(repo/'.worktrees/train/scripts/v23_synth_prepare.py')]
    values={'repo':test,'root':Path.home()/'Downloads/train+public_test','parent-plan':repo/'kaggle/jobs/v22a-f4-fri-seg01/plan.local.json','collected':repo/'outputs/kaggle/v22a-f4-fri-seg01/collected','output':output,'shared-inputs':shared,'asr-record':test/'asr.json','asr-metadata':repo/handoff['asr_final']['metadata_path']}
    for key,value in values.items():command += ['--'+key,str(value)]
    subprocess.run(command,stdout=subprocess.DEVNULL,check=True)
    result=json.loads((output/'cpu-preflight.json').read_text())
    out={k:result[k] for k in ['rows_per_epoch','rows_by_pool','synth_fraction','planned_updates','checkpoint_interval','public_checkpoint_sources','synth_hold_rows','gpu_jobs_launched']}
    out.update(fixture_only=True,actual_batch_accepted=False,status='CPU_PREPARE_PASS',exact_F4_parent_sources=result['resume']['next_position']['sources_seen'])
    atomic_json(repo/'work/v23a/synth-prepare-fixture.json',out);print(json.dumps(out))
