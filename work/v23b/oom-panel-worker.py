"""Inference-only memory regression panel; unchanged LLM and visible inputs."""
import argparse,json,hashlib
from pathlib import Path
from submission_entrypoint import runtime_config
from submission_runtime import HardWatchdog,run_guarded_samples
from v20_g1_evaluate import sha,verify_files,verify_fit_checkpoint
from v208_public import require_reference
from v22_asr_task_eval import PairedASRSample
from lifemate.data import read_jsonl
from lifemate.run_io import RunStore,atomic_json

def main():
    p=argparse.ArgumentParser()
    for name in ['stage','base','training','asr','panel','output']:
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--arm',choices=['baseline','fixed'],required=True)
    a=p.parse_args(); stage=a.stage; bundle=stage/'public-input'
    reference=json.loads((stage/'reference.json').read_text())
    spec=require_reference(reference,stage/'spec.json',stage)
    manifest=json.loads((bundle/'manifest.json').read_text())
    assert manifest['training_eligible'] is False
    verify_files(bundle,manifest['files_sha256'])
    verify_fit_checkpoint(a.training,a.base,spec)
    verify_files(a.asr,spec['asr_sha256'],linked_root='/kaggle/input')
    panel=json.loads(a.panel.read_text())
    source=read_jsonl(bundle/'data/public_test/public_test.jsonl')
    assert hashlib.sha256('\n'.join(r['id'] for r in source).encode()).hexdigest()==manifest['selection_sha256']
    indexed={r['id']:r for r in source}; ids=panel['ids']
    assert len(ids)==panel['samples'] and len(set(ids))==panel['samples'] and len(panel['failed_ids'])==3
    rows=[indexed[k] for k in ids]
    assert all(set(r)<={'id','context','history','audio'} for r in rows)
    config=runtime_config({**spec['controller'],'timeout':50},measurement_budget=True)
    settings={'root':str(bundle/'data'),'split':'public_test','model':str(a.base),'asr_model':str(a.asr),'config':config,'cuda_attention':'memory-efficient','cuda_dtype':'float16','fewshot':None,'initial_state_hashes':{k:manifest['initial_state_hashes'][k] for k in ids},'training':str(a.training),'fit_spec':spec,'asr_kind':reference['asr_kind']}
    metadata={'status':'running','purpose':'inference-only memory regression; not a portal candidate','samples':len(ids),'arm':a.arm,'panel_sha256':sha(a.panel),'source_sha256':reference['source_sha256'],'spec_sha256':sha(stage/'spec.json'),'watchdog_seconds':50,'training':False,'promotion':False,'worker_sha256':sha(Path(__file__))}
    from v21_offline_guard import install
    install()
    watchdog=HardWatchdog(PairedASRSample,settings,startup=1200,seconds=50,measurement_budget=True)
    with RunStore(a.output,metadata,ids,resume=False) as store:
        run_guarded_samples(rows,store,watchdog,a.output.with_suffix('.watchdog'))
        store.update_metadata({'status':'complete','model_load_seconds':watchdog.load_seconds})
    traces=read_jsonl(a.output.with_suffix('.traces.jsonl'))
    predictions=read_jsonl(a.output)
    summary={'arm':a.arm,'samples':len(traces),'execution_errors':sum(bool(r.get('execution_error')) for r in traces),'timeouts':sum(bool(r.get('timed_out')) for r in traces),'failed_ids':[r['id'] for r in traces if r.get('execution_error')],'empty':sum(not r['tool_calls'] for r in predictions),'asr_sha256':spec['asr_sha256'],'panel_sha256':sha(a.panel)}
    atomic_json(a.output.with_suffix('.summary.json'),summary)
    print(json.dumps(summary),flush=True)
if __name__=='__main__':
    main()
