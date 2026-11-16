import json,os,sys
from pathlib import Path
sys.path[:0]=['scripts','src']
from autopilot_state import now,atomic_write
previous=json.loads(Path('research/lifemate/v11-p-research11-plan.json').read_text())
control=json.loads(Path('outputs/v11-p/research11-mmr-heldout-01.json').read_text())
policy=json.loads(Path('outputs/v11-p/quota-calibration-01.policy.json').read_text());assert policy['selected']['threshold'] is None
plan={'id':'P11-Research12','created_at':now(),'priority':'CPU while R lock; model only after mandatoryP2/P3/P4','question':'Does the already frozen max1empty quota retain fixedMMR coverage while reversing its empty-demo increase?','measured_trigger':'P11-041 MMR gold309/421,audio283/416 but empty92/98 vs81/94; rejected.','source':previous['source'],'control':'Frozen research11 MMR0.7 reports; BM25 trace/token replay remains reference check.','candidate':'Only add existing quota max1empty to fixedMMR ranked32 BEFORE token selection; no high-confidence exception, no change toMMR0.7/cosine/bank/top32/tokenbudget or agent input. MMR rank itself unchanged.','data':previous['data'],'cpu_gate':{'gold_coverage_at_least_frozen_MMR':309,'audio_coverage_at_least_frozen_MMR':283,'gold_empty_at_most_BM25':81,'audio_empty_at_most_BM25':94},'model_gate':'Only if allCPU gates pass, append afterP2/P3/P4; same-day mainE5 gold>=1 thenaudioΔ>0,CIlo>-.5,falseempty<=+2. Kaggle required forBEST.','status':'preregistered-cpu-only','tune':False,'limitation':'New one-factor follow-up ontrainheldout afterfailedMMR; not retuning oldplan. CachedASR older platform; not evidence ofASR2 agent gain.'}
p=Path('research/lifemate/v11-p-research12-plan.json');assert not p.exists();atomic_write(p,plan)
p=Path('research/lifemate/P-NOW.md');s=p.read_text().replace('Research9 request-only và11 MMR CPUREJECT vìempty tăng;10coverageceiling lưu;không đổiP2.','Research12≤45ph:MMR+quota max1empty CPUheldout;plan khóa309/283coverage,81/94empty;khôngđổiP2.')
t=p.with_suffix('.tmp');t.write_text(s);os.replace(t,p)
entry={'id':'P11-046','time':now(),'claim':'Preregister one-factor heldout follow-up: add already frozen max1empty quota to fixedMMR0.7; require keepingMMR309/283coverage and restoringBM25empty<=81/94. NoMMR retuning orP2 changes; optional model queue afterP2/P3/P4 only.','evidence':str(Path('research/lifemate/v11-p-research12-plan.json')),'status':'hypothesis'}
p=Path('research/lifemate/P-FINDINGS.jsonl');assert entry['id'] not in p.read_text();f=p.open('a');f.write(json.dumps(entry,ensure_ascii=False)+'\n');f.close()
p=Path('research/lifemate/p-sources.jsonl');f=p.open('a');f.write(json.dumps({'time':now(),'action':'reuse_verified_primary','question':plan['question'],'source':plan['source'],'scope':'MMR motivatesdiversity;max1empty derives lockedP2policy, not established bypaper.'})+'\n');f.close()
s=Path('outputs/v11-p/research11-mmr-heldout-01.local.py').read_text().replace('v11-p-research11-plan.json','v11-p-research12-plan.json').replace('research11-mmr-heldout-01.json','research12-mmr-quota-heldout-01.json')
s=s.replace('  return ranked','  filtered=[];empty_seen=False\n  for row in ranked:\n   if not row["actual_calls"]:\n    if empty_seen:continue\n    empty_seen=True\n   filtered.append(row)\n  return filtered')
s=s.replace("'mmr':MMRBank", "'mmr_quota':MMRBank").replace("stats['mmr']", "stats['mmr_quota']")
a=s.index("gates={'gold_");b=s.index('\nassert set(gates)',a)
s=s[:a]+'''gates={'gold_coverage_at_least_frozen_MMR':b['gold']['covered_names']>=plan['cpu_gate']['gold_coverage_at_least_frozen_MMR'],'audio_coverage_at_least_frozen_MMR':b['audio']['covered_names']>=plan['cpu_gate']['audio_coverage_at_least_frozen_MMR'],'gold_empty_at_most_BM25':b['gold']['empty_demos']<=plan['cpu_gate']['gold_empty_at_most_BM25'],'audio_empty_at_most_BM25':b['audio']['empty_demos']<=plan['cpu_gate']['audio_empty_at_most_BM25']}
'''+s[b:]
p=Path('outputs/v11-p/research12-mmr-quota-heldout-01.local.py');assert not p.exists();p.write_text(s)
print(plan['cpu_gate'])
