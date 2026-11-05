# LifeMate — ENG v13
## Independent plan-execute branch: user-required stage gates
- On `codex/pipeline-plan-execute`, work is the user's independent architecture experiment, not the ENG owner session. Preserve all owner jobs, schedules and worktrees; use the teammate workflow in `docs/COLLABORATION.md`.
- User instruction, 06 November 2026: after EACH stage, seriously evaluate whether it is sound and needs improvement before advancing. Completion or a green notebook is not acceptance.
- Follow `research/lifemate/PLAN_EXECUTE_STAGE_GATES.md`. Record evidence, failures, regressions, limitations and an explicit proceed/revise/stop decision for every stage. Fix and re-evaluate failures before advancing.
- The first Kaggle launch is preflight only. Full152 requires a separate evidence-bound review after collecting the preflight outputs. No automatic preflight-to-full escalation or quality/BEST promotion.

## Main-repository owner role (do not assume ownership from a teammate branch)
- ENG owns the main repo on `codex/lifemate-autopilot`: implementation, experiments, Kaggle, BEST, submission, Docker and latency.
- Current instruction: `research/lifemate/codex-v13.md`; follow `research/lifemate/CHONG-QUEN-CONTEXT.md`.
- Start every turn with ENG-NOW, shared INBOX-ENG, changed/owned tickets, open claims and disk space. Keep ENG-NOW <=30 lines and ENG-FINDINGS append-only after each result.
- Shared bus: `outputs/handoff/v13/`; atomic writes under `.lockdir`. Run only ARCH-approved tickets; Phase 0 integration is explicitly authorized by v13.
- ARCH owns `.worktrees/train`; never edit its worktree, NOW, claims or jobs. Send ticket messages through INBOX-ARCH.
- Mac model screening: shared `mac-model.lockdir`, one model job. Kaggle confirms; BEST uses T4x2/FP16/pip evidence. Never infer A30 from T4.
- Account pool acc1-acc8; mkdir/atomic claim before push, one GPU job/account, real quota/source access, status >=10min, no duplicate push; CPU2 and preflight4.
- Notebook/dataset private; no labels/final_state/dev-B/validation upload; no public tuning. One ToolEnv/sample, actual calls, watchdog30, context <=16384, LLM <5B/total <6B.
- Section5b overrides all older resource/retry/phase caps: disk floor60GiB and protected paths remain; preserve claim/model locks and ticket review.
- Disk rules: `research/lifemate/disk-policy.md`; claim flow: `research/lifemate/codex-v7.2-accounts.md`, subject to latest v13 section5b.
- Full training only inside an ARCH-approved B1/B2 ticket. No model run except approved D-FIT during Phase 1.
- No helpers/subagents, browser control, merge to main, force-push, spending or portal submission. Drive only for policy backups.
- Exactly one hourly ENG schedule; older schedules remain disabled. Do not end while work or jobs remain. On user stop: save ENG-NOW, pause ENG schedule, never cancel Kaggle.
- Preserve old outputs/snapshots; atomic state, one journal/run. Never commit data, audio, weights, predictions, secrets or absolute paths.
- Before every code commit: full unittest with LIFEMATE_DATA_ROOT and Ruff. Commit/push only authorized ENG/integration files to autopilot; maintain draft PR #7.
- Prose artifacts in English; user messages in Vietnamese. Stop after Phase 4.
