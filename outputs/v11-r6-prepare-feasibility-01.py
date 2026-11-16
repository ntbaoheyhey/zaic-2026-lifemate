import hashlib,json
from pathlib import Path
from r11_rationalize import digest
from lifemate.data import read_jsonl
from lifemate.asr import audio_references,audio_path
from lifemate.run_io import atomic_json,timestamp

out=Path('outputs/v11-r6-asr-pair-train16-plan-01.json');assert not out.exists()
inputs=[Path(p) for p in ('outputs/splits.json','outputs/p4-training-partition-01/manifest.json','outputs/v8-r-agent-heldout-150-01/manifest.json')]
original,partition,heldout=[json.loads(p.read_text()) for p in inputs]
raw={r['id']:r for r in read_jsonl(Path('data/train/train.jsonl'))}
allowed=set(partition['partitions']['train'])-set(heldout['ids'])
blocked_audio={audio for sid in set(raw)-allowed for audio in audio_references(raw[sid])}
allowed={sid for sid in allowed if raw[sid]['audio'] not in blocked_audio}
ids=sorted(allowed,key=lambda s:hashlib.sha256(('R6-2026:'+s).encode()).hexdigest())[:16]
assert len(ids)==16 and set(ids)<=set(original['partitions']['train'])
model=Path('models/v7-b-asr2-8bit-01')
inputs += [Path('data/train/train.jsonl'),Path('scripts/r11_asr_alternatives.py'),Path('src/lifemate/asr.py'),Path('scripts/r11_rationalize.py'),Path('scripts/render_fewshot_training.py'),Path('src/lifemate/run_io.py'),Path('src/lifemate/data.py'),Path(__file__)]
inputs += sorted(p for p in model.iterdir() if p.is_file())
inputs += [audio_path('data','train',raw[sid]['audio']).relative_to(Path.cwd()) if audio_path('data','train',raw[sid]['audio']).is_relative_to(Path.cwd()) else Path('data/train')/raw[sid]['audio'] for sid in ids]
api=Path('../../.venv-full/lib/python3.11/site-packages/mlx_audio/stt/models/qwen3_asr/qwen3_asr.py')
assert api.exists();inputs.append(api)
plan={'time':timestamp(),'status':'CPU-prepared-not-launched','job':'v11-r6-asr-pair-train16-01','ids':ids,'partition':'TRAIN only, source and currentaudio disjoint from all excluded rows','selection':'SHA256(R6-2026:source_id), first16 after split/audio exclusion, no labels/ASR-result selection','model':str(model),'decode':{'temperatures':[0.0,0.7],'top_p':1.0,'top_k':0,'seed':2026,'max_tokens':256,'language':'Vietnamese'},'input_sha256':{str(p):digest(p) for p in inputs},'supervisor_seconds':300,'prerequisites':'R5step4+step8 complete, Pcleanup released, shared Maclock and disk>=120GiB','go_no_go':'If zero oracle worderror recovery on fixedTRAIN16, stop this sampled arm; otherwise prepare actual paired agent with full history ASR and30s timing. Oracle is never inference selector.','scope':'Single fixed sampled alternative, not ranked beam nbest; no extra model or training; no claim of recovered agent score'}
atomic_json(out,plan)
print(json.dumps({'plan':str(out),'allowed_sources_after_audio_exclusion':len(allowed),'samples':len(ids),'inputs':len(inputs),'api_sha':digest(api)}))
