import json,os
from pathlib import Path
from autopilot_state import locked,now
p=Path('outputs/v11-p/research35-overhead-01.json');d=json.loads(p.read_text());assert d['calls']==2691 and d['selection_reproducible'];s=d['summary'];stamp=now()
f=Path('research/lifemate/P-FINDINGS.jsonl')
with locked(f):
 ids=[int(json.loads(l)['id'].split('-')[1]) for l in f.read_text().splitlines() if json.loads(l)['id'].startswith('P11-')]
 finding={'id':f'P11-{max(ids)+1:03}','time':stamp,'claim':f"Research35:299disjointheldoutqueries x3policies x3passes=2691candidate calls, ordered selections identical across repeats. MMR hostCPU p95{s['mmr']['p95_ms']:.3f}ms/max{s['mmr']['max_ms']:.3f}ms versusquota p95{s['quota']['p95_ms']:.3f}ms. Full32rerank computes5456cosines. No optimization or newarm warranted from this limited overhead diagnostic; excludes tokenization/LLM and cannot predict CUDA/A30 latency. LiveMMRaudio untouched.",'evidence':str(p),'status':'confirmed'}
 with f.open('a') as out:out.write(json.dumps(finding,ensure_ascii=False)+'\n');out.flush();os.fsync(out.fileno())
p=Path('research/lifemate/P-NOW.md');text=p.read_text().replace('Research35 đang đo CPU MMR overhead heldout','Research35 xong: MMRcandidate p95 13,90ms hostCPU,không suyCUDA');assert len(text.splitlines())<=30;p.with_name('.P-NOW.tmp').write_text(text);os.replace(p.with_name('.P-NOW.tmp'),p)
print(finding['id'])
