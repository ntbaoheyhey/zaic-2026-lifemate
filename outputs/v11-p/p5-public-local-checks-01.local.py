import json,os,subprocess,hashlib
from pathlib import Path
from autopilot_state import atomic_write,now
from cuda_latency import digest,verify_bundle
from retrieval_public_gate import load_retrieval_reference,select_retrieval_snapshot
root=Path('.').resolve();gate=Path('outputs/kaggle/v11-p-retrieval-a152-01')
source=Path('outputs/v11-p/p5-public-cpu2-01/cpu2.local.py')
for index in range(2):
 job=Path(f'outputs/kaggle/v11-p-mmr-public-p{index}-01')
 run=json.loads((job/'run.json').read_text());assert run['status']=='prepared' and run['quality_gate_passed'] and run['preflight_layouts']==4
 assert digest(job/'kernel/notebook.ipynb')==run['notebook_sha256'] and digest(job/'dataset/bundle.tar.gz')==run['archive_sha256']
 selected,report=load_retrieval_reference(gate,gate/'score-01.json','main-mmr-quota')
 best=select_retrieval_snapshot(json.loads((gate/'run.json').read_text()),json.loads(Path('outputs/BEST.json').read_text()),report)
 assert run['candidate_snapshot']==best
 assert (job/'payload/package/package.json').read_bytes()==(gate/'payload/package/package.json').read_bytes()
 verify_bundle(job/'payload/dev-a-input',audio=True)
 rows=[json.loads(line) for line in (job/'payload/public-input/public_test/public_test.jsonl').read_text().splitlines()]
 assert len(rows)==317 and len({r['id'] for r in rows})==317
 for row in rows:assert not {'label','labels','final_state','audio_text','transcript','gold_tool_calls'}&row.keys()
 paths=[p for p in (job/'payload').rglob('*') if p.is_file()]
 assert not any(any(x in {'validation','dev-b','access_token','.env','kaggle.json'} for x in p.parts) or p.suffix=='.safetensors' for p in paths)
 meta=json.loads((job/'kernel/kernel-metadata.json').read_text());assert meta['is_private'] is True
 cpu=job/'cpu2';cpu.mkdir()
 command=['docker','run','--rm','--platform','linux/amd64','--network','none','--mount',f'type=bind,src={job.resolve()}/payload,dst=/staged,readonly','--mount',f'type=bind,src={job.resolve()}/payload/public-input,dst=/public,readonly','--mount',f'type=bind,src={source.resolve()},dst=/check/cpu2.py,readonly','--mount',f'type=bind,src={cpu.resolve()},dst=/out','-e','PYTHONPATH=/staged/package/src:/staged/package/scripts:/opt/lifemate','--entrypoint','python','lifemate:pipeline-02-main-e5','/check/cpu2.py']
 with (cpu/'driver.log').open('x') as log:result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,timeout=120)
 atomic_write(cpu/'driver.json',{'time':now(),'exit':result.returncode,'script_sha256':digest(source),'package_sha256':digest(job/'payload/package/package.json'),'image':'lifemate:pipeline-02-main-e5','network':'none'})
 assert result.returncode==0
 c=json.loads((cpu/'report.json').read_text());assert c['status']=='PASS' and c['total_environments']==c['total_actual_calls']==4 and c['samples']==2
 atomic_write(job/'local-ready.json',{'time':now(),'status':'PASS','samples':317,'cpu2':str(cpu/'report.json'),'preflight_layouts':4,'preparation_log':f'outputs/v11-p/p5-prepare-part{index}-01.log','notebook_sha256':run['notebook_sha256'],'archive_sha256':run['archive_sha256'],'privacy':'317 unlabeled public rows, same sanitized dev-A bundle; no validation/dev-B/weights/credentials; private metadata verified','package_sha256':digest(job/'payload/package/package.json')})
 print(json.dumps({'job':job.name,'local_ready':True,'samples':317,'preflight':4,'CPU2_actual_calls':4}),flush=True)
