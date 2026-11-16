from pathlib import Path
import json,hashlib,sys
sys.path.insert(0,'scripts')
from autopilot_state import locked,atomic_write,now
held=set(json.loads(Path('outputs/v8-r-agent-heldout-150-01/manifest.json').read_text())['ids'])
p=Path('outputs/kaggle/v7-b-asr2-epoch-01/payload/training-data/source-partitions.json');d=json.loads(p.read_text())
a=set(d['train']);b=set(d['train-heldout'])
out={'agent_heldout_n':len(held),'asr_train_n':len(a),'asr_loss_heldout_n':len(b),'agent_heldout_in_asr_train':len(held&a),'agent_heldout_in_asr_loss_heldout':len(held&b),'agent_heldout_in_neither':len(held-a-b),'partition_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'source':str(p),'implication':'302-case gold agent panel only. Do not treat302audio cases as independent end-to-end heldout.13notgradienttrained were ASRlossselection sources;1outside requires provenance audit.'}
atomic_write('outputs/v12-q/asr-overlap.json',out)
with Path('research/lifemate/Q-FINDINGS.jsonl').open('a') as f:f.write(json.dumps({'id':'Q12-010','time':now(),'claim':'Qualification of Q12-008: LLM-heldout150 is NOT end-to-end ASR-heldout;136trainedASR,13ASRlossheldout,1neither. Proposed302panel valid only as gold agent development, not fresh audio confirmation.','evidence':dict(out,command='PYTHONPATH=scripts .venv-full/bin/python outputs/v12-q/asr_overlap.py'),'status':'confirmed'},ensure_ascii=False)+'\n')
with Path('research/lifemate/q-sources.jsonl').open('a') as f:f.write(json.dumps({'time':now(),'query':'Q4 check ASR2 gradient/validation exposure for proposed heldout150','sources':[str(p),'outputs/kaggle/v7-b-asr2-epoch-01/results/asr-lora-result/run.json'],'command':'PYTHONPATH=scripts .venv-full/bin/python outputs/v12-q/asr_overlap.py'},ensure_ascii=False)+'\n')
hp=Path('outputs/handoff/research-v12.json')
with locked(hp):
 h=json.loads(hp.read_text());h['Q']['answers_to_W']['CRITICAL_audio_holdout']='Q12-010: ASR2 source-partitions shows136/150agentheldout inASRtrain,13ASRlossheldout,1neither.302panel only gold-agent; DO NOTclaim302independentaudio. Need audio confirmation devA152 under currentfreeze; devB/validation remains locked until authorized.'
 h['Q']['updated']=now();atomic_write(hp,h)
p=Path('research/lifemate/Q-NOW.md');t=p.read_text().replace('302mẫu hợp lệ nhưng adaptive,không đủpower.','302mẫu gold-agent hợp lệ nhưng adaptive,không đủpower;136/150heldout đãtrainASR nên không302audio độc lập.').replace('Q12-001..009','Q12-001..010');tmp=p.with_suffix('.md.q.tmp');tmp.write_text(t);tmp.replace(p)
print(json.dumps(out))
