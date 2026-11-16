from pathlib import Path
import json
p=Path('outputs/v11-p/p3-final-cpu2-01.py');assert not p.exists()
s=Path('outputs/v11-p/retrieval-cpu2-05/cpu2.py').read_text()
s=s.replace("pkg=Path('/opt/lifemate/package')", "pkg=Path('/staged/package')")
s=s.replace("release=json.loads(Path('/opt/lifemate/release.json').read_text())\nruntime=verify_runtime(release['runtime'],structural=True)","runtime=verify_runtime(json.loads((pkg/'configs/control-runtime.json').read_text()),structural=True)")
start=s.index("banks={'main-e5':");end=s.index("\nrows=",start)
s=s[:start]+"assert meta['retrieval_arms']==['main-e5','main-mmr-quota']\nbanks={'main-e5':FewShotBank(*args),'main-mmr-quota':MMRQuotaBank(*args)}"+s[end:]
s=s.replace("rows=read_jsonl('/new/input.jsonl');assert len(rows)==2","rows=read_jsonl('/staged/dev-a-input/data/train/train.jsonl')[:2];assert len(rows)==2")
s=s.replace("sample.root=Path('/input')","sample.root=Path('/staged/dev-a-input/data')")
s=s.replace("pkg/meta['model_directory'],local_files_only=True", "Path('/opt/lifemate/package')/meta['model_directory'],local_files_only=True")
s=s.replace("meta=json.loads((pkg/'package.json').read_text());spec=meta['fewshot']", "meta=json.loads((pkg/'package.json').read_text());spec=meta['fewshot']\nimport hashlib\nfor name in ['tokenizer.json','tokenizer_config.json','chat_template.jinja']:\n assert hashlib.sha256((Path('/opt/lifemate/package')/meta['model_directory']/name).read_bytes()).hexdigest()==meta['merged_checkpoints']['model']['files_sha256'][name]")
s=s.replace("'/new/quota-policy.json'","'/unused-policy'")
s=s.replace("'samples':2,", "'samples':2,'payload_meta_sha256':hashlib.sha256((pkg/'package.json').read_bytes()).hexdigest(),")
p.write_text(s);compile(s,str(p),'exec')
plan={'status':'prepared-not-run','requires':'Terminal qualified MMR audio, exact freshly staged package; do not stage false qualification','script':str(p),'image':'lifemate:pipeline-02-main-e5','platform':'linux/amd64','network':'none','package_mount':'outputs/kaggle/v11-p-retrieval-a152-01/payload -> /staged read-only','harness_mount':'outputs/v11-p/p3-final-cpu2-01.py -> /check/cpu2.py read-only','output':'outputs/kaggle/v11-p-retrieval-a152-01/cpu2','PYTHONPATH':'/staged/package/src:/staged/package/scripts:/opt/lifemate','command':['python','/check/cpu2.py'],'runtime':'verify exact Python/torch/CUDA libs/packages against staged control-runtime; no GPU inference','arms':['main-e5','main-mmr-quota'],'cases':4,'tests':'actual packaged controller/tokenizer/bank/ToolEnv/calls; deterministic ASR/LLM only. Check sameLLM tokenizer hashes.'}
q=Path('outputs/v11-p/p3-final-cpu2-plan-01.json');assert not q.exists();q.write_text(json.dumps(plan,indent=2)+'\n');print(json.dumps(plan))
