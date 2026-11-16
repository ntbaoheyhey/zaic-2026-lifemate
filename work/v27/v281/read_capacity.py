"""Read quotas only; actual exhaustive inventory remains mandatory at admission."""
import sys
from common import ROOT, HERE, load, write, now
sys.path.insert(0, str(ROOT / 'outputs/handoff/v22/A/g1/operations-source-v1'))
from v25_collect import authenticate
rows = []
for account in load(ROOT / 'outputs/handoff/v22/LANES.json')['lanes']['M']['accounts']:
    if account in ('acc14', 'acc15', 'acc21'):
        continue
    quota = authenticate(ROOT, account).quota_view().gpu_quota
    hours = (quota.total_time_allowed - quota.time_used - quota.time_reserved).total_seconds() / 3600
    rows.append({'account': account, 'time': now().isoformat(), 'remaining_hours': hours,
                 'reserved_hours': quota.time_reserved.total_seconds() / 3600, 'idle_verdict': None})
    print(account, round(hours, 3), flush=True)
write(HERE / ('capacity-' + now().strftime('%H%M%S') + '.json'), rows)
