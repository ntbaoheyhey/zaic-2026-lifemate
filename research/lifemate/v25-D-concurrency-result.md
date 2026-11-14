# Lane D GPU concurrency measurement

Two private, data-free GPU batch notebooks ran simultaneously on one released
account on 14 November 2026. Each notebook reported two Tesla T4 devices and slept
for 240 seconds. Their measured GPU execution intervals overlapped by
235.120258 seconds. Both notebook pushes created version 1, and both completed.

The shared concurrency limit is now two GPU sessions per owned account. This
does not guarantee immediate scheduling or replace a fresh quota and complete
live-inventory check before every push. Admission reserves the remaining caps of
busy jobs, the new job's cap, and a one-hour margin; queued jobs reserve their
entire cap. Ownership and account-loan deadlines still apply.

The account's quota fell by 0.1438422222 hours across both probes. This is an
aggregate quota observation, not a per-job allocation or a multiplier inferred
from the number of devices. The probes waited in Kaggle's queue before running.

Execution receipts, push-response hashes, quota values and status observations
are pinned in `outputs/handoff/kaggle-concurrency.json`. The completion marker is
`outputs/handoff/v22/v25D-D0.done`. Lane A and lane B received the result through
the existing D handoffs. No model, training data or evaluation labels were used.

The admission patch was already tested in commit `c3345b91` (12 targeted tests).
This result changes no training or inference code. The current chat retains its
single 15-minute schedule; the other lanes' schedules are unchanged.
