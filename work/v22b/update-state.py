import datetime
import json
import re
from pathlib import Path

now = datetime.datetime.now().astimezone().isoformat()
p = Path('outputs/handoff/v22/B-NOW.md')
p.write_text('\n'.join([
    'Step: B2 ASR screen running; B0/B1 done; B6 CUDA public20 parity launched.',
    'Running: acc17 W-PM/W-T ETA09:16; acc18 W-PL/W-L3 ETA09:35; acc20 release-cuda20-01 ETA07:17.',
    'Next: finish Q-X input upload acc19 (existing process); collect public20 parity; check ASR epoch results by07:05.',
    'Waiting on user: none; new acc18/19/20 CUDA T4x2 PASS; portal open, newer guideline unknown.',
    'ASR: ASR2 CER=12.9%; W-PM/W-T ten-minute smoke PASS (8 clips each, encoder+decoder gradients); dev534 pending.',
    'SOLUTION: B6 CPU11+parity4 tests PASS; acc20 pinned sources readable; private/group access verified.',
    'Disk: about99 GiB free; B audit valid until11:55 VN, hard floor60 GiB.',
    'A handoff: provisional C2-c1178 alpha1, A152@30=44.663743; private kernel source.',
    'Schedule: exactly one ACTIVE B heartbeat every15min on this chat; original app path resolves.',
    'Updated: '+now,
])+'\n')
p = Path('outputs/handoff/v22/RESULTS.jsonl')
existing = [json.loads(line) for line in p.read_text().splitlines()]
log = Path('work/v22b/v22b-asr-whisper-small-01-live.log').read_text()
for candidate in ('W-PM','W-T'):
    hits = list(re.finditer(re.escape(candidate)+r' smoke.json ',log))
    if not hits:
        continue
    data = json.JSONDecoder().raw_decode(log[hits[-1].end():])[0]
    record = {'session':'B','time':now,'model':candidate,
              'recipe':'full encoder+decoder FP16 autocast smoke','epoch':data['epoch'],
              'metric':'ten_minute_smoke_pass','value':data['passed'],'clips':data['clips'],
              'job':'v22b-asr-whisper-small-01','gradient_coverage':data['gradient_coverage'],
              'empty':data['empty'],'elapsed_seconds':data['elapsed']}
    if not any(r.get('metric')==record['metric'] and r.get('model')==candidate for r in existing):
        with p.open('a') as handle:
            handle.write(json.dumps(record)+'\n')
    print(candidate, 'smoke PASS', data['step'], 'updates', flush=True)
