"""Refresh the resumed chat handoff from current claims and the last live read."""
import json
import shutil
import tomllib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
bus = root / 'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
path = bus / 'V27-NOW.md'
previous = datetime.fromisoformat(path.read_text().split()[0])
assert (now-previous).total_seconds() <= 1800, 'Repair/report a heartbeat gap before updating'
active = []
for file in (Path.home()/'.codex/automations').glob('lifemate*/automation.toml'):
    record = tomllib.loads(file.read_text())
    if record['status'] == 'ACTIVE':
        active.append(record)
assert len(active) == 1 and active[0]['target_thread_id'] == '01a1df1b-32ac-7f62-8808-0ac898d963eb'
assert active[0]['rrule'] == 'FREQ=MINUTELY;INTERVAL=15'
claims = load(root/'outputs/handoff/kaggle-claims.json')['claims']
live = {r['account']: r for r in load(root/'work/v27/live-vk/summary.json')}
duties = {
 'acc1': 'G1e c2472 recovery: tested finite-ERROR path and separate plan GO required; cap4113s,128 sources remain',
 'acc2': 'G1a final public; collect at terminal',
 'acc3': 'soup(a,b) public; collect at terminal',
 'acc4': 'G1f final matched A152 launching; S3 export metadata GO, local weights download in work/v27/s3-weights-download-r0.log',
 'acc5': 'G1b final public; collect at terminal',
 'acc6': 'G1d c1440 A152; collect and check at terminal',
 'acc7': 'S3 P50 shard after21:00 controller freeze and bound source; soup(a,b) A152 collected/checker GO',
 'acc8': 'S3 short P30 shard after21:00 freeze and quota admission; soup(a,c) A152 collected/checker GO',
 'acc9': 'soup(a,c) public queued; preserve exact job',
 'acc10': 'S3 parity after freeze/source; G1f training collected2600/650/0skips; no extra training arm',
 'acc11': 'G1c final public; collect at terminal',
 'acc12': 'G1d final public; F5-init handoff priority after §P checks',
 'acc14': 'G1d c1440 public already submitted18:59; do not duplicate',
 'acc15': 'G1d first/final soup A152 already submitted18:56; collect at terminal',
 'acc16': 'G1g first public queued; preserve exact job',
 'acc17': 'G1f final public launched under fresh admission; source/plan GO',
 'acc18': 'G1d first/final soup public queued; preserve exact job',
 'acc19': 'Proof1-pre all-off P50; collect/check before21:00 freeze',
 'acc20': 'G1g seed2 training, hard end Monday02:00; soup(d,g) after final binding GO',
 'acc21': 'G1c final A152 queued; preserve exact job',
}
rows, idle = [], []
terminal = {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}
for number in [*range(1,13),*range(14,22)]:
    account = f'acc{number}'
    snapshot = live[account]
    jobs = [c for c in claims if c['account']==account and c['status'] in {'running','claimed','pushing'}]
    statuses = [(c['job'],c.get('last_remote_status') or 'SUBMITTED') for c in jobs]
    if not any(status not in terminal for _,status in statuses):
        idle.append(account)
    value = '; '.join(job+':'+status for job,status in statuses) or '0'
    rows.append(f"| {account} | {value} | {snapshot['quota_h']:.3f} ({snapshot['time'][11:16]}) | {duties[account]} |")
checked = []
for name in ('v26a-soup-g1a-g1b-a152-02','v26a-soup-g1a-g1c-a152-02'):
    file = bus / f'C/v27C-{name}.json'
    if file.exists():
        r = load(file)
        assert r['verdict']=='GO'
        checked.append(f"{name}: {r['value']:.9f} (delta {r['delta_unrounded']:+.9f})")
lines = [now.isoformat()+' v27.6 new session active; user pause lifted',
 'Authority: codex-v27-single.md preserved verbatim; MD5 00817775dcee23c3f673d0abb5431260. R0 live refresh19:08-19:09 overrides the19:01 handoff. No active pause.',
 'BEST57.65 = G1d-first c360 + WPL all5036e4 + recovery/date cap3 on453ae9f1; replacement >=58.15. A2B.best_llm_now bound, final_llm unset. G1a-mid56.00/token55.60; controller stays453ae9f1.',
 'Public budget27/30 remains; only3 reviewer files submitted. Every new handoff requires §P counters/A152/identity<85% and separate GO; max3 files/message/hour. No new public handoff.',
 'S1b handed17:20,15,754,351,961B; MD5b9d29831b71845f6ec568ffef73aa5e5, K1-K4/C4 GO. Portal result unknown; remind21:00 and23:00 if still absent. S1 invalid but preserved.',
 'S3 primary: freeze21:00, sealMon04:00/C4GO05:00/hand07:00; S2-pre fallback seal10:00/hand12:00. Final tarMon21:00, upload23:00, portal23:59. G1d scored timing1 timeout/69 slow meets1/70 only narrowly; parity must repeat.',
 'B22/VK complete, independent GO18:27:59; measured swap58.60693785min. Rehearsal-only archive reclaimed; image/context retained. Preserve all sealed archives.',
 'Live corrections: soup-d A152 submitted18:56; G1d-c1440 public18:59/A15219:01. All preserved. G1f finalized during handoff: raw checker2600 sources/650 updates/0skips GO, public+matchedA152 plans GO.',
 'S3 export COMPLETE; raw metadata checker GO,11,924,776,957 inference bytes downloading. Required after terminal download: collect-s3-weights-r0.py check-weights; no image/parity qualification yet.',
 'A152 previously checked: G1a92.286018075 (+5.095029240), G1b91.682947900 (+4.491959064), G1d92.609649123 (+3.354551151). New separately checked: '+'; '.join(checked)+'.',
 'G1e ERROR finite2472/2600,618updates,0skips. Original14h leaves4113.422696658s. Scoped recovery implementation/tests in train; no new run before separate raw/plan GO and live admission. Original failed claim stays failed.',
 'Idle accounts by latest remote evidence: '+', '.join(idle)+'. Each assignment/prerequisite below; no launch without fresh full inventory/quota. S3 parity is blocked on scheduled21:00 freeze/source, not on quota alone.',
 f'Disk free{shutil.disk_usage(root).free/2**30:.2f}GiB; ordinary80/build-export-load95 floors. Download owns only inference weights; no training checkpoints on Mac.',
 'Exactly one ACTIVE15min heartbeat: lifemate-v27-m-t-phi-n-m-i-15-ph-t-2, reassigned to current chat; all other LifeMate schedules PAUSED. No helpers or browser control.',
 '| Account | Latest owned claims | Quota h (VN observation) | Next job / prerequisite |',
 '|---|---|---:|---|',*rows]
path.write_text('\n'.join(lines)+'\n')
print(json.dumps({'time':now.isoformat(),'idle':idle,'active_heartbeat':active[0]['id']}))
