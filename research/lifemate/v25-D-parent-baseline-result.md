# Lane D matched parent baseline

Measured on 15 November 2026 with the frozen F5-c1646 alpha1 adapter,
cards off, W-PL all5036 epoch4 for audio, and the registered inference
contract. The third parent attempt completed within its 1.5-hour cap.
Only lightweight evidence was collected; scoring ran on the Mac CPU.

| Panel | Samples | Score at 50 seconds | Empty | Timeouts at 50 seconds | T4 samples over 30 seconds |
|---|---:|---:|---:|---:|---:|
| A152 | 152 | 71.7084 | 13 | 0 | 4 |
| H20 | 20 | 77.3333 | 1 | 0 | 0 |
| SYNTH_HOLD | 100 | 88.8000 | 2 | 0 | 0 |

A152 at the 30-second cutoff is 69.0769. All three panels are complete,
with no execution errors. KB's measurement contract and local label pins
match this baseline exactly.

The existing KB segment-one collapse alarm is A152 below 51.7084 or
nonfinite loss. Final slot eligibility requires A152 at least 66.7084
and at most 23 empty predictions, plus the unchanged file and C-review
requirements. These are alarm and eligibility thresholds, not model
rankings. The failed K-P1 branches remain closed.

Evidence: `outputs/handoff/v22/v25D-parent-off-score/report.json`,
SHA256 `b3a4e89892c5d90d501d0be7e0f7995e06dc3b49d0898a0eeee8516e1e5b8aeb`;
collection: `outputs/kaggle/v25d-parent-off-03/collected/collection.json`.
Six panel/watchdog measurements were appended to the shared results log.

The v25.1 slot plan remains active: KB targets T2-2, with registration
by Monday 00:00; R candidates compete for T2-4 by Monday 07:30.
A cards model needs at least one public point above the best no-cards
file, with scores received by Monday 09:00 for the regular final choice.
