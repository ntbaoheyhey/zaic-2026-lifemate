# V27 final wave: current-session commands

These commands are prepared, not evidence that any final checkpoint is complete.
Run from the main repository. Do not start a second agent or a background launcher.

1. Collect each terminal training job with the existing `scripts/v26a_kaggle.py collect` command, its claimed account, `--repo .`, `--operations-source outputs/handoff/v22/A/g1/operations-source-v1`, and `--session V27`. Original V26 claims are adopted through the shared claims helper.
2. Run `.venv/bin/python work/v27/checker/final-checkpoint.py a` (replace the arm letter). A complete collection, 2600 sources, finite training state/logs, source bindings and independent GO are required. Skips are reported explicitly. A capped partial checkpoint is not a final.
3. Run `.venv/bin/python work/v27/materialize-final.py a`. This creates the public and matched A152 transports from the actual checked checkpoint. Existing preparations are never overwritten.
4. Run `.venv/bin/python work/v27/checker/final-plans.py a`. Both exact transport hashes require GO before pushing either job.
5. Use `scripts/v26a_kaggle.py push` separately for each blueprint job/account, with `--repo . --operations-source outputs/handoff/v22/A/g1/operations-source-v1 --session V27 --original-launch outputs/kaggle/v25a-f4-0163eab2c0-both-01/launch --deadline 2026-11-16T08:00:00+07:00`. Each push performs fresh complete inventory/quota admission under the shared lock. Do not bypass dependency access failures or duplicate a prior push attempt.
6. Target public+A152 launches within15min after training ends. Check both source and parent report bindings again during local scoring. D parent reports retain their original spec/at_50 schema; `checked_parent_score` verifies and normalizes it without rounding. F4 reference is `v26d-f4-a152-recovery-date-01`; F5 reference is `v26d-f5-a152-recovery-date-v27-01`.

Public delivery still requires634/634 kit validation, timeout50=0, T4>27.5s<=48, exact matched unrounded A152 delta>=-1, separate raw-result checker GO and a later user-reported public score before shipping. Preparation checkers do not grant result or delivery GO.

Tested training changes:87870eab and91cf6da1; full2141 tests with50 skips, tracked-source Ruff, targeted10 tests and real F4-parent receipt integration passed. Operational materialization/checker scripts are syntax-checked; terminal-only stages remain unexecuted until real finals arrive.
