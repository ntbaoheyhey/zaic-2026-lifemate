"""Record the actual merged-session W4b stage without frozen bus writes."""
from common import ROOT,HERE,REGISTRY,job,load,sha,now
import shutil
from datetime import datetime
bus=ROOT/'outputs/handoff/v22';claims=load(ROOT/'outputs/handoff/kaggle-claims.json')['claims'];own_jobs={job(k,kind) for k in REGISTRY for kind in ('public','merge')}|{r['job'] for r in load(HERE/'parity-registry.json')['jobs']};current=[c for c in claims if c['job'] in own_jobs]
snapshots=sorted(HERE.glob('status-*.json'),key=lambda p:p.stat().st_mtime)
latest={r['job']:r for r in load(snapshots[-1])} if snapshots else {}
release=ROOT/'outputs/release/v28-s82'
checks=bus/'C'
choice=load(HERE/'model-choice.json')['candidate'] if (HERE/'model-choice.json').exists() else 'pending all15submission jobs terminal/reviewed per new user instruction'
local_stage='not started'
for path,label in [
 (release/'local-export-v279/started.json','transfer started'),
 (release/'local-export-v279/collection.json','transfer produced; weights checker pending'),
 (checks/'v27C-s82-local-weights-v279.json','local weights GO; context pending'),
 (release/'materialization-v279.json','context produced; checker pending'),
 (checks/'v27C-s82-context-v279.json','context GO; parity/seal pending'),
 (checks/'v27C-s82-seal-v279.json','seal GO; build pending'),
 (release/'final-build-v279/plan.json','build started'),
 (release/'final-build-v279/image.json','image built; remaining K/CPU3/archive gates pending'),
 (checks/'v27C-s82-final-v279.json','C4 receipt present; read verdict before final handoff')]:
 if path.exists():local_stage=label
full_parity=load(checks/'v27C-s82-full-parity-v281.json') if (checks/'v27C-s82-full-parity-v281.json').exists() else None
if full_parity and full_parity['separate_checker'] and full_parity['verdict']=='NO-GO':
 local_stage='local weights preserved; full parity NO-GO; no context/build'
cleanup=load(HERE/'s1-space/check.json') if (HERE/'s1-space/check.json').exists() else None
stamp=now()
old_first=(bus/'V27-NOW.md').read_text().splitlines()[0]
gap=''
if (stamp-datetime.fromisoformat(old_first.split()[0])).total_seconds()>1800:
 gap='heartbeat_gap: previous='+old_first.split()[0]+' resumed='+stamp.isoformat()+'; current-chat heartbeat active; automatic handoff was not a pause.'
 with (HERE/'heartbeat-gaps.log').open('a') as f:f.write(gap+'\n')
headers=[stamp.isoformat()+f' v28.1 ACTIVE: s82 {local_stage}; parity qualification in progress; model choice={choice}',
'Authority: research/lifemate/codex-v28-single.md v28.1 PLUS latest user wait-for-submissions instruction in work/v27/v281/user-wait-submissions.json. It overrides clock-only18:00freeze; r02 amendment checkerGO.',
'Correction already sent14:05: c720 is NOT FINAL; optional Drive upload, no portal submission/test before18:00 selection. Preserve tar/image/completed receipts; no recheck/repack/delete.',
'Best scored challenger s82=59.02000; s83=58.36; s81=58.18. All three exact-score checkers GO; s82 intake producer/checker GO. c720=58.33000 remains pre-built fallback. Budget header: '+(bus/'PUBLIC-BUDGET.md').read_text().splitlines()[0]+'. Never replay score recorders.',
'W4b s81=[720,1080],s82=[720,2600],s83=[720,1080,1440,2600]: all public/export pairs launched by14:54; actual-launch checkersGO. Optional s84 unpushed: insufficient pair-launch time. Lastscore17:30.',
'4/4 production-pinned numerical/integration testsPASS,0skips; launcher/export3testsPASS; idle pair admission3testsPASS; separate source/plan checkersGO. Failed old-PEFT test/import/lock evidence preserved.',
'Candidate public/export launch cutoff15:00 passed; no late new candidates. Parity uses launch_parity.py serially, fresh full inventory/quota and existing full physical caps+newcap+1hreserve; max2sessions under measured D receipt.',
'acc11/12/14/15/21 EXCLUDED: unrelated or unmatched live GPU work; preserve. Actual s81 public=acc19/export=acc4. Planning r02 needs acc18>=9physicalGPUh after public for its p1 pair; fresh locked admission remains mandatory.',
'All three public files handed/scored/checked: s81 timing3/63,s82 0/60,s83 3/59. All15parity jobs launched before17:30; separate launch checkersGO. s82 alone has local route. c720 timing exception does not transfer.',
'Parity host r02 GO/7tests: P50p1/P30p1=7200s/4physicalGPUh; P50p0/P30p0/notebook=9000s/5physicalGPUh; lateststart17:30,finish20:00. No further cap shortening. Private-grant helper5tests/independent preparationGO; actual access checks still required.',
'NEW user instruction17:41: wait for all15remaining parity submission jobs to finish and be collected/raw-reviewed before choosing. No automatic18:00freeze. See user-wait-submissions.json and checked guard. Targettar21:30/hard22:00 remain; report any conflict. One15minheartbeat active untilportalresult/23:59.',
'C720complete:P50 632exact+2permittedprefixes;P30 575exact+59verifiedprefixes,0unexplained;notebook317/317;useraccepted4timeouts/66slow;K1-K5/K5b/CPU3/K3twice/C4GO.',
'Candidate tar outputs/release/v27-g1d-c720/final-build-v279/zac2026_lifemate_v27_c720.tar.gz;15758030348bytes;MD5 0e4c5ece0a4a1bda6d18b906c4d00ebb;SHA256 9b343b8ed9535d9c2958a4c63c0d2743e813b19b41f4d363a09a7cb63cdfe8af.',
'FrozenLB2A/A2LB/V27B-NOW unchanged;nohelpers/browser/Driveupload/portalsubmission. Disk>=80always/>=95build/export/load;nofurtherdeletionapproved.',
f'Actual W4b claims={len(current)}; free{shutil.disk_usage(ROOT).free/2**30:.2f}GiB; s82 local stage={local_stage}. Approved3image/2container/8cache S1 cleanup '+('DONE/checkerGO,actual32.36GiB recovered' if cleanup and cleanup['verdict']=='GO' else 'pending')+'. No further deletion authorized. Remote statuses below are latestobserved,notfreshfullinventory exceptlaunchreceipts.']
if gap:headers.insert(1,gap)
if full_parity and full_parity['separate_checker']:
 headers.insert(2,f"s82 completed full-parity checker {full_parity['verdict']}: P50 {full_parity['p50_identical']}/634 exact+{full_parity['p50_permitted_prefixes']} permitted prefixes; P30 {full_parity['p30_unexpected']} unexpected; notebook {full_parity['notebook_identical']}/317; timing {full_parity['timeouts_at_50s']} timeouts/{full_parity['T4_over_27_5s']} slow. W2 s82:634 P30 samples,0hard kills/0restarts. Keep receipts/weights; no replay. Final selection still requires all15terminal/raw-reviewed jobs.")
elif (HERE/'s82-p50p0-diagnosis.json').exists():
 headers.insert(2,'Parity blocker18:24: s82P50p0 raw bindingGO but262/317exact,4hardkills/3restarts then56model_unavailable; context deferred pending full qualification. New qualified-choice preparation19tests/checkerGO enforces existing full-parity before final selection. All15jobs still must finish; no freeze.')
rows=[]
for account in load(bus/'LANES.json')['lanes']['M']['accounts']:
 cs=[c for c in current if c['account']==account]
 def observed_status(c):
  snapshot=latest.get(c['job'],{})
  return snapshot['status'] if snapshot.get('time','')>c.get('last_verified_at','') else c.get('last_remote_status',c['status'])
 text=', '.join(c['job']+':'+observed_status(c) for c in cs) or 'no W4b claim; not an idle verdict'
 if account in ('acc11','acc12','acc14','acc15','acc21'):text='EXCLUDED: unrelated or unmatched live GPU; preserve'
 quota=next((str(c.get('quota_at_claim')) for c in reversed(cs)), '14:08refresh only;freshadmissionneeded')
 rows.append(f'| {account} | {text} | {quota} |')
(bus/'V27-NOW.md').write_text('\n'.join(headers+['','| Account | W4b/known live work | Quota h at actual admission |','|---|---|---|']+rows)+'\n')
print({'time':now().isoformat(),'W4b_claims':len(current),'disk_free_gib':round(shutil.disk_usage(ROOT).free/2**30,2)})
