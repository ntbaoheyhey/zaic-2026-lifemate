# LifeMate autonomous development

- Trước khi làm gì, đọc `research/lifemate/HANDOFF.md` và
  `outputs/autopilot-state.json`. Kiểm tra job nền còn chạy không trước khi
  khởi chạy job mới.
- User instruction source: `research/lifemate/codex-mega-prompt-v2.1.md`.
- Work on `codex/lifemate-autopilot`; one draft PR into `codex/lifemate-baseline`.
- Never merge into baseline/main or force-push without explicit user approval.
- Do not spend money, add unlisted models/datasets, or change recorded contest
  rules without asking. Existing listed-model comparison is limited to E6.
- Agent input excludes labels, final_state and hidden environment files.
- One ToolEnv per inference sample; preserve all actual calls; no external API.
- Training/few-shot/trajectories come ONLY from the original train partition.
- Keep `outputs/splits.json` unchanged. Validation is locked until G5:
  one audio run per final candidate, at most two candidates, all uses recorded.
- At most six dev-B uses; reserve each use before starting a replay/inference
  run and record it in the experiment journal. Paired runs count separately.
- Split creation and train deduplication are metadata audits, not model evals;
  track access separately, never tune on held-out labels/results.
- LLM <5B; all inference models/adapters <6B. Audit declared and real counts.
- External models/data must predate 2026-10-26 and have suitable licences.
- Preserve the baseline CLI default until a candidate passes its gate.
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
- User preference (2026-11-02): use subagents only when truly necessary.
  Prefer work in the main agent; do not delegate merely for convenience.
- Preserve user steering and pauses; do not relaunch interrupted jobs blindly.
- Save handoff before compaction; saving a file is not actual compaction.
- Use only documented/native compaction. Never start another Codex app-server
  or edit session history to compact. Existing threshold is documented in HANDOFF.
- Repeated same failure three times: record blocker, switch to independent work.
- Follow P0–P7 gates, P2 <=15 iterations and plateau/stop rules in the prompt.
- Ask only for decisions enumerated in prompt §1.3; record them in HANDOFF and
  continue independent authorized work. Do not infer permission from silence.
