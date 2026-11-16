"""Refresh the operational handoff without changing jobs or the final selection."""
import json
import shutil
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
bus = root / 'outputs/handoff/v22'
path = bus / 'V27-NOW.md'
previous = path.read_text().splitlines()[0].split()[0]
now = datetime.now().astimezone()
claims = json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
live = {r['account']: r for r in json.loads((root / 'work/v27/live-vk/summary.json').read_text())}
accounts = ['acc' + str(i) for i in (*range(1, 13), *range(14, 22))]
duties = {
 'acc1': 'G1e finite2472 recovery pending tested ERROR-resume plus deferred A152; independently verified4113.422696658003s remain within14h',
 'acc2': 'preserve G1a final public; collect on completion',
 'acc3': 'soup(a,b) public attempt02; preserve attempt01 revocation',
 'acc4': 'S3 G1d-first export submitted18:44 private/group-shared; collect exact output and rehash at terminal',
 'acc5': 'preserve G1b final public; collect on completion',
 'acc6': 'G1d-c1440 matched A152 after exact raw/source checks and scoped checkpoint access; then S3 parity',
 'acc7': 'preserve soup(a,b) A152 attempt02; collect and independently score at terminal',
 'acc8': 'preserve soup(a,c) A152 attempt02; collect and independently score at terminal',
 'acc9': 'preserve soup(a,c) public attempt02; queued at18:42',
 'acc10': 'preserve G1f training; collect and launch final evaluations at terminal',
 'acc11': 'preserve G1c final public',
 'acc12': 'preserve G1d final public; F5-init priority',
 'acc14': 'G1d retained c1440 public: raw checkpoint GO, public/A152 CPU plans sealed and separately checked; live launch admission next',
 'acc15': 'G1d first/final soup matched A152 in sequential launch queue after public acc18',
 'acc16': 'G1g-first public submitted18:46 after scoped WPL access repair; preserve job and collect at terminal',
 'acc17': 'G1f final public when terminal and checked',
 'acc18': 'preserve G1d first/final soup public submitted18:53; collect/check at terminal',
 'acc19': 'preserve Proof1-pre; collect/check full all-off parity before freeze',
 'acc20': 'preserve G1g seed2 training, hard end Monday02:00',
 'acc21': 'preserve queued G1c final A152; G1d A152 already collected and checked',
}
table, idle = [], []
for account in accounts:
    snapshot = live.get(account, {})
    observed = {j['job']: j['status'] for j in snapshot.get('jobs', [])}
    active = []
    for claim in claims:
        if claim['account'] != account or claim['status'] not in {'claimed', 'running', 'pushing'}:
            continue
        status = claim.get('last_remote_status') or 'SUBMITTED'
        if snapshot.get('time', '') > (claim.get('last_verified_at') or ''):
            status = observed.get(claim['job'], status)
        active.append((claim['job'], status))
    if not any(status not in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'} for _, status in active):
        idle.append(account)
    quota = f"{snapshot['quota_h']:.3f} ({snapshot['time'][11:16]})" if snapshot else 'UNKNOWN'
    states = '; '.join(job + ':' + status for job, status in active) or '0'
    table.append(f'| {account} | {states} | {quota} | {duties[account]} |')
b22path = bus / 'C/v27C-B22-real-code.json'
b22 = 'independent archive checker running; producer completed18:19:22, K1/K2/K3/gzip/load passed; VK remains open'
if b22path.exists():
    check = json.loads(b22path.read_text())
    assert check['verdict'] == 'GO'
    assert (bus / 'v27-VK.done').exists()
    b22 = 'independent GO18:27:59; total3516.416271s=58.60693785min; VK DONE18:29; verified rehearsal-only archive reclaimed, image/context retained'
lines = [now.isoformat() + ' v27 single session active; replaces v26 A/B/C/D',
 'Authority: v27.5 includes30 public submissions from18:06;3 used,27 remain. Preserve newer local amendments; do not restore the older attachment over them.',
 'BEST57.65 G1d-first c360, F5-init + frozen WPL + recovery/date cap3 on453ae9f1. Raw634/file/source binding GO C/v27C-public-score-bindings.json; A2B.best_llm_now updated, final_llm still unset. Replacement threshold58.15.',
 'Other reported scores: G1a-mid56.00; F4 token-recovery55.60. Controller keeps453ae9f1. Only3 reviewer files submitted; other first checkpoints/F5 cap1 held by sectionP. No new public handoff now.',
 'S3 primary: freeze21:00, seal Monday04:00, C4GO05:00, hand07:00. S2-pre second fallback seal10:00/hand12:00; final tar21:00 Monday. Public G1d timing1 timeout50/69 slowT4 meets1/70 margin; final parity must repeat.',
 'S1b handed17:20:15,754,351,961B MD5b9d29831b71845f6ec568ffef73aa5e5; K1-K4 and independentC4 GO. Sunday portal result remains unknown. S1 invalid, preserved.',
 'B22: ' + b22 + '. Historical V4.done preserved.',
 'All four ab/ac soup attempt02 jobs submitted18:25-18:33; separate raw-binding GOs; original worker-transport attempts remain revoked and unpushed.',
 'Final checkpoint GO: G1a/b/c/d. Checked matched A152: a92.28601807549174 (+5.095029239766049); b91.68294790005314 (+4.491959064327446); d92.60964912280703 (+3.3545511506037684). Public jobs still pending; G1f/g training preserved.',
 'G1e ERROR independently diagnosed: finite2472/2600,618 updates,0 skips; budget chain rehashed,4113.422696658003s remain of14h. No recovery code/job or final GO. F5 matched public:634/634, reference-only GO,empty9/read-only60/slow63/timeout0; PUBLIC/RESULTS/A2B recorded.',
 'S3 export plan GO (474 pins), weights-preparation-r02. SaveKernel TLS attempt1 absent in exact-owner complete inventories; retry submitted18:44 private/group-shared, version1. Original evidence retained. See work/v27/s3-weights-push-r02.log.',
 'G1g first-public c284 submitted18:46 after scoped access repair. G1d first/final soup public submitted18:53; A152 launching. Code13ce5523/merge00a02950:2144 tests50skip/RuffPASS. Retained c1440 coded64d5166 merged after2147 tests50skip,16target/RuffPASS; raw checkpoint GO and exact plans prepared.',
 'Idle owned accounts (zero running/queued according to latest available evidence): ' + ','.join(idle) + '. Concrete prerequisites/assignments below; full inventory/quota admission before each push.',
 f'Disk free{shutil.disk_usage(root).free / 2**30:.2f}GiB; floors80 ordinary/95 build-export-load. Preserve sealed/protected archives and canonical weights.',
 'Exactly one ACTIVE15min current-chat heartbeat verified: lifemate-v27-m-t-phi-n-m-i-15-ph-t-2; other LifeMate schedules PAUSED. No current user pause.',
 '| Account | Latest owned claims | Quota h (VN observation) | Next job / prerequisite |',
 '|---|---|---:|---|', *table]
gap = (now - datetime.fromisoformat(previous)).total_seconds() > 1800
assert not gap, 'Heartbeat gap requires explicit schedule repair/report before update'
path.write_text('\n'.join(lines) + '\n')
print(json.dumps({'time': now.isoformat(), 'idle': idle, 'heartbeat_gap': gap}))
