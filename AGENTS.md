# LifeMate autonomous development

- Trước khi làm gì, đọc `research/lifemate/HANDOFF.md` và
  `outputs/autopilot-state.json`. Kiểm tra job nền còn chạy không trước khi
  khởi chạy job mới.
- Current authorization: `research/lifemate/codex-orchestrator-v2-prompt.md`.
  Read `.codex-orchestrator-v2/GOAL.md` when present: GOAL v2 > CLI resume
  prompt > v3 > v2.1. RESUME authorized 2026-11-02; v2 prep is not a launch.
  Only the user starts the orchestrator; its sequential codex exec roles are
  authorized. Workers never call Codex/helpers/subagents themselves.
  T009 train ASR is accepted; historical transcript printing was log hygiene,
  not a contest violation. Do not rerun ASR or block downstream work over it.
- Work on `codex/lifemate-autopilot`; one current draft PR into `main` (see HANDOFF/state).
- Never merge into main, force-push, spend money, or add unlisted
  models/datasets. Skip forbidden work, record reason, continue permitted work.
  Apply stricter contest rules if sources conflict; model comparison is E6.
- Agent input excludes labels, final_state and hidden environment files.
- One ToolEnv per inference sample; preserve all actual calls; no external API.
- Training/few-shot/trajectories come ONLY from the original train partition.
- Keep `outputs/splits.json` unchanged. Validation is locked until G5:
  one audio run per final candidate, at most two candidates, all uses recorded.
- At most six dev-B uses; reserve each use before starting a replay/inference
  run and record it in the experiment journal. v3 section7.3 counts the G1
  baseline/candidate pair as one use. Other pairs count separately; preserve
  historical charges. Journal every member of the G1 pair.
- Split creation and train deduplication are metadata audits, not model evals;
  track access separately, never tune on held-out labels/results.
- LLM <5B; all inference models/adapters <6B. Audit declared and real counts.
- External models/data must predate 2026-10-26 and have suitable licences.
- Preserve baseline CLI default until G1; then adopt tested winner defaults.
- v3 P2/P3/P5 latency: candidate timeouts <= control, P95 <= control+1s.
  G5 requires measured CUDA P95 <=25s, timeouts <=2%, hard watchdog30s.
  Keep legacy gate functions/results; never infer CUDA speed from M3.
- Each experiment changes one factor, uses identical IDs to its control, and
  records config, source/model/data provenance, score, timing and decision.
- Never overwrite old outputs. Resume only with identical provenance.
- Implement and test flags before invoking them.
- Do not hard-code dev app/tool names, IDs, arguments or content into policies.
- Never claim static hypotheses, unit tests or gold replay as model quality.
- Run only ONE model/GPU job on this Mac at a time; jobs may run for hours.
- Check PID identity/start time, not only existence, before resuming a job.
- Long jobs: detached process, log under outputs/logs, PID/command/artifacts in
  state and HANDOFF; inspect tail -n 5 and compact counts, never entire logs.
- Diagnostic scripts print <=40 lines; write per-sample details only locally.
- Avoid cat on large files. Read bounded sections; inspect raw content only
  for one focused training/dev-A case, never dump full transcripts or traces.
- After each completed step, atomically update state and HANDOFF (<=150 lines),
  append one aggregate record per run, and commit the finished step.
- Before each code commit: full unittest suite, Ruff lint and format check.
- Do not commit broken code. If blocked, commit only the handoff explanation.
- Data, audio, weights, raw transcripts/traces stay gitignored. Only the exact
  aggregate journal research/lifemate/experiments.jsonl is exempted.
- User instruction (2026-11-02): do not use helpers or subagents.
  Perform all work directly in the main chat; no delegation.
- Preserve user steering and pauses; do not relaunch interrupted jobs blindly.
- Save handoff before compaction; saving a file is not actual compaction.
- Use only documented/native compaction. Never start another Codex app-server
  or edit session history to compact. Existing threshold is documented in HANDOFF.
- Repeated same failure three times: record blocker, switch to independent work.
- v3 P2: <=10 new iterations including <=4 latency runs; three discarded
  consecutively means freeze best and move on. No approval checkpoints.
  v2 explicitly opens ONLY L3/L4, separately vs C1; preserve historical counts
  and3 discards, reserve new rounds within10/4; do not reopen other P2 runs.
- v3 section1.3: plateau/control wins/G4 fails3/Kaggle unavailable -> record
  decision and continue next permitted work; never wait for approval.
- Disable the30min automation and periodic backups; ignore stale deliveries.
  No new automation, heartbeat or checkpoint schedule. Save after each step.
- CPU-only code/tests/audits may proceed during a model job; keep the running
  source immutable (prepare future src edits outside it until job completes).
- Queue jobs with id/command/reason/conditions in state; HANDOFF includes queue
  and schedule. VN deadlines: Nov2 A0; Nov3 latency; Nov5 P2/G1; Nov6 P3/G2/G3;
  Nov4 night train ASR; Nov6–9 LoRA; Nov10 G4; Nov11–12 CUDA; Nov13 validation;
  Nov14–15 bundle; freeze Nov16. Finish early when possible. At a deadline,
  freeze best and advance; do not claim unmet gates passed.
