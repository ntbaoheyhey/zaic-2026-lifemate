import json,os
from pathlib import Path
from autopilot_state import atomic_write,locked,now
b=Path('outputs/v11-p/p3-accounts-readiness-02');stamp=now();d=json.loads((b/'acc5-statuses.json').read_text());assert d['idle'] and len(d['statuses'])==48
for role in ['llm','asr']:assert json.loads((b/f'acc5-{role}-metadata-check.json').read_text())['verified']
quotas={a:float(next(q['remaining'] for q in json.loads((b/(a+'.json')).read_text())['requests']['quota']['data'] if q['resource']=='GPU').removesuffix('h')) for a in ['acc1','acc2','acc3','acc4','acc5']}
assert max(quotas,key=quotas.get)=='acc5'
report={'time':stamp,'candidate_account':'acc5','gpu_hours_remaining':quotas,'highest_idle_accessible_account':'acc5','inventory_items':48,'source_metadata_hashes_verified':True,'source_evidence':[str(b/f'acc5-{role}-metadata-check.json') for role in ['llm','asr']],'inventory_evidence':str(b/'acc5-statuses.json'),'prior_unknown':'R old regex omitted CANCEL_ACKNOWLEDGED; exact current CLI reply confirmed acknowledged cancellation. No R jobs/state changed.','no_claim_or_push':True,'remaining':['Terminal MMRaudio qualified','Final payload CPU2 and preflight4','Fresh quota/inventory and shared atomic claim at push']}
out=b/'summary.json';assert not out.exists();atomic_write(out,report)
p=Path('research/lifemate/P-FINDINGS.jsonl')
with locked(p):
 ids=[int(json.loads(l)['id'].split('-')[1]) for l in p.read_text().splitlines() if json.loads(l)['id'].startswith('P11-')];fid=f'P11-{max(ids)+1:03}'
 finding={'id':fid,'time':stamp,'claim':'P3readiness:acc5highestfreequota23.53h,48kernelsallterminal,actualLLM+ASRmetadata downloaded and exacthashverified. PrioroldUNKNOWN is CANCEL_ACKNOWLEDGED omitted by Rregex, confirmedCLI; noRstate/jobmutation. Otherfreequotas20.06/18.86/19.69/18.58h. No claim/push; finalMacgate/CPU2/preflight4/freshreservation stillrequired.','evidence':str(out),'status':'confirmed'}
 with p.open('a') as f:f.write(json.dumps(finding,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
p=Path('outputs/handoff/candidates.json')
with locked(p):
 h=json.loads(p.read_text());h['P_v11']['kaggle_readiness']={'report':str(out),'candidate_account':'acc5','gpu_hours_remaining':23.53,'ready_except':['Macgate','CPU2','preflight4','freshclaim'],'no_claim':True};h['P_v11']['updated_at']=stamp;atomic_write(p,h)
p=Path('research/lifemate/P-NOW.md');s=p.read_text().replace('P3 readiness đang kiểm quota/source/inventory; status đã báo14:50 (P11-141)','P3 acc5:quota23,53h/48terminal/sourcehashPASS,chưa claim (P11-144)');assert len(s.splitlines())<=30;p.with_name('.P-NOW.tmp').write_text(s);os.replace(p.with_name('.P-NOW.tmp'),p)
print(fid)
