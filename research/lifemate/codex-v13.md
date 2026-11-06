# LifeMate v13 — Breakthrough program: evidence-first redesign, gated big bets, locked pipeline, team split

> Written 06/11/2026 (VN), after the v12 Q/W research pack. **Two Codex sessions share this file:**
> - **ARCH** (research, design, review, decisions) runs in `zaic/.worktrees/train`, branch `codex/lifemate-train`.
> - **ENG** (implementation, experiments, Kaggle, BEST, submission) runs in the main repo `zaic`, branch `codex/lifemate-autopilot`.
>
> Save this file as `research/lifemate/codex-v13.md` in both locations. All prose output should be English, except messages to the user, which are Vietnamese.
>
> **Mandatory:** follow `research/lifemate/CHONG-QUEN-CONTEXT.md`. ARCH keeps `ARCH-NOW.md` and `ARCH-FINDINGS.jsonl`; ENG keeps `ENG-NOW.md` and `ENG-FINDINGS.jsonl`. Re-read them after every autocompact, and never act from memory.

---

## 0. Why v13 exists (verified facts; do not re-derive)

| Configuration | dev-A Kaggle audio (152) | Public | Mac gold text |
|---|---|---|---|
| pipeline-01 (base LLM, E5) | 22.73 | 22.59 | 32.25 |
| main FT + E5 | 27.40 | 26.44 | 31.47 |
| **main FT + MMR (BEST)** | **30.56** | **29.68** | **40.72** |

- **Loss map of BEST on audio:** wrong tool 24.7 pts, wrong argument 20.9, incomplete or intent 8.6, extra calls 6.6, false empty 5.3, missing read 3.2.
- **Oracle tool-set on gold:** about 50. Adding oracle arguments reaches about 70. These oracle gains do not add up.
- **Small tweaks have stalled:**
  - tool filter: +0.29;
  - 8-update SFT pilot: Δ0;
  - auxiliary ASR: −1.25;
  - semantic retrieval did not beat MMR.

  v12 recommended a cautious +2–5 pts path.
- **Data facts:**
  - 1,081 train dialogs; only 803 sources were used in the main FT;
  - the fast FT dropped 57% of pairs at cap 6,144;
  - R3 (549 verified trajectories) and R4 (3,092 entity-swap trajectories) exist but have never been trained on.
- **Rules (S27, quoted):** total < 6B params, LLM < 5B, context ≤ 16,384, offline, 1×A30, 30 s per sample, one ToolEnv, all actual calls in the submission. Public models and data must be released before 26/10/2026 with a suitable licence. **"Synthetic data may be generated"** in development; no external model or service at inference.
- **Measurement:** n=152 gives a 95% CI about ±4.5 pts. Detecting +2 at 80% power needs about 1,550 sources. Small gains cannot be confirmed; **only large effects are measurable**, which is another reason to bet big.

**User goal:** a real breakthrough, a jump of tens of points rather than +2. Every pipeline step must be grounded in reputable sources (peer-reviewed papers, official model cards or tech reports, reproducible empirical reports), then adapted to LifeMate, then **verified by our own decisive tests**. Changes must follow a structured process, not trial and error. The final deliverable is a **locked pipeline** plus a **team work-split**.

## 1. Big-bet hypotheses (ARCH must verify or refute these first, with sources)

Our in-domain setting (same tool catalog, same environment schema, train ≈ test distribution) is where **supervised in-domain fine-tuning normally dominates few-shot prompting** by a wide margin. Our FT gives roughly the same gold score as no FT (31.5 vs 32.3 with E5). That is anomalous and is the single most important thing to explain. Candidate big bets:

- **B1 — "SFT done right" (in-domain, inference-identical).** Train on *all* train sources with *every* assistant step, rendered **byte-identically** to inference (same system prompt, same catalog, same demo-selection policy or none, same history and observation format, same stop token), with no dropped pairs (compact the schema or context instead of dropping), assistant-only loss, and enough epochs (literature: 2–3). Cheap decisive pre-test **D-FIT**: score current main on **its own training sources** (gold text, 100 sources). If it cannot fit train (score far below 80), the recipe or render is broken, which is a bug, not a capacity limit.
- **B2 — Verified synthetic trajectory scale-up (APIGen-MT / ToolACE style), allowed by S27 in development.** Use a strong open **teacher** offline (released before 26/10/2026, permissive licence; the model must fit Kaggle T4×2 or the Mac 36 GB in 4-bit) to generate new Vietnamese user requests and trajectories over the **train** environments and tool catalog. Keep only those that **replay in ToolEnv with a valid state and pass schema plus a self-consistency check**. Target 5–20k verified samples. Then SFT (B1 recipe).
- **B3 — Grounded, constrained action decoding.** Argument values and IDs must come from the user input or real observations. Use a state/observation tracker plus constrained decoding of IDs and enums against observed candidates. The tool name is constrained to the catalog. This targets the 20.9 pts lost to arguments without new training.
- **B4 — (only if sources justify it) model swap**, for example a function-calling-specialised ≤ 5B model with Vietnamese evidence. It must beat Qwen3.5-4B in a paired test; do not swap based on leaderboard numbers alone.

ARCH may add or replace bets **only with sources**. Each bet needs a decisive test that can be run cheaply first.

## 2. Structured change process (both sessions must follow it)

All work flows through **tickets** on a shared bus: `outputs/handoff/v13/` (shared by both worktrees via the `outputs/` symlink). Write files atomically (tmp + `mv`) under the mkdir lock `outputs/handoff/v13/.lockdir`.

- `outputs/handoff/v13/tickets/T-<nnn>.json` has the following fields:
  - `id`, `title`, `bet` (B1–B4 or infra);
  - `stage`: `proposed → designed → reviewed → approved → running → measured → decided`;
  - `owner`: ARCH or ENG;
  - `hypothesis`, `sources` (IDs from the source ledger);
  - `mechanism` (why it should help LifeMate, tied to a measured error group);
  - `design` (exact change, control, dataset, metric, stop and keep criteria fixed **before** running);
  - `cost` (GPU-h, disk GB, RAM, wall time);
  - `result`, `decision`, `decided_by`, `timestamps`.
- `outputs/handoff/v13/SOURCES.jsonl` is the single source ledger: id, url, authors or org, year, venue or type, exact short quote containing the number, accessed date, reliability (peer-reviewed / tech report / model card / blog). Claims backed only by blogs cannot approve a ticket.
- `outputs/handoff/v13/DECISIONS.md` is an append-only decision log: date, ticket, decision, evidence and the numbers behind it.
- `outputs/handoff/v13/PIPELINE-SPEC.md` is the living spec of the candidate pipeline. **Every step** (audio decode, ASR, text normalisation, context build, demo selection, prompt render, decoding, parser, controller loop, grounding, ask/finish, ToolEnv, output) must name: current choice, reference practice with source ID, gap, and owning ticket.

**Rules:**
1. ENG runs nothing that is not `approved`. ARCH approves only if the ticket has sources, a mechanism tied to a measured loss, pre-registered criteria and a cost within budget (section 5).
2. One variable per ticket. A combination is its own ticket after its parts are decided.
3. Pre-register the metric before running. Primary is the official proxy score. Secondary: error-group deltas, empty, timeouts, P95. Decisions use paired bootstrap by source. Because n is small, **a big bet is kept only if Δ ≥ +5 on the dev panel with CI lower bound > 0**, or if it passes its decisive pre-test and the follow-up full test.
4. Every result goes to FINDINGS, the ticket and DECISIONS. Negative results are recorded too.
5. **Do not test what literature or our existing artifacts can already answer.** ARCH must first check the ledger and the v10/v11/v12 findings (`Q-FINDINGS`, `W-FINDINGS`, `D-FINDINGS`, `L-FINDINGS`, `P-FINDINGS`, `R-FINDINGS`).

## 3. How the two sessions connect

- **Each turn, both sessions start by reading:**
  - `<ROLE>-NOW.md`;
  - `outputs/handoff/v13/INBOX-<ROLE>.md` (items tagged `[new]` → act, then mark `[ack <time>]`);
  - tickets whose `owner` is them or whose stage changed since last turn (compare with the `last_seen` list in `<ROLE>-NOW.md`);
  - `df`.
- **Messaging:** to ask or hand off, append to the other side's `INBOX-<OTHER>.md` with a ticket id. Never edit the other side's NOW file, worktree or claims.
- **Heartbeat:** each session writes `outputs/handoff/v13/heartbeat-<ROLE>.json` (time, current ticket, next check) every turn. If the other heartbeat is older than 3 h, note it in your NOW and continue with your own tickets. Do not take over its work.
- Exactly one hourly schedule per session, pointing to `<ROLE>-NOW.md` and this file. Disable older schedules (A, R, Q, W, D, L, P).

## 4. Phases and deliverables

### Phase 0 — Restart cleanly (both sessions, ≤ 1 h)
- **ENG:** merge `origin/codex/lifemate-train`, run tests and Ruff, and confirm that BEST (main + MMR) artifacts and hashes are intact.
- **ARCH:** import v12 sources into `SOURCES.jsonl` and write the first `PIPELINE-SPEC.md` from the current code and the v12 docs.
- Check Kaggle claims for leftovers (a job on acc5 was noted). Never cancel a job; record it.

### Phase 1 — Research sprint for big bets (ARCH leads, about 1 day; ENG builds infra in parallel)
**ARCH:**
1. For each bet B1–B4, write a literature dossier `outputs/handoff/v13/dossier-B<k>.md` (≤ 2 pages) covering:
   - what has been shown, where, with numbers (sources);
   - conditions under which it works;
   - how it maps to our error groups;
   - known failure modes;
   - the cheapest decisive test.
2. Cover at least: APIGen-MT/xLAM-2, ToolACE, Hammer (function masking), Gorilla, TinyAgent, STaR/RFT, constrained decoding (Outlines, XGrammar, LMFE), state tracking in τ-bench/BFCL multi-turn, and in-domain SFT vs ICL comparisons. Also list teacher-model candidates with licence, release date and memory needs, and check the S27 wording on synthetic data and teacher use.
3. Identify the **3 highest expected-value tickets** and move them to `designed`.

**ENG (in parallel; infra only, no model runs except D-FIT):**
- **INF-1:** a single render path for training and inference, plus a byte-diff test between the training render and the inference render of the same step. It must fail on any mismatch.
- **INF-2:** an evaluation harness with a fixed dev panel (152 dev-A, plus a fixed train-heldout panel for gold text, as v12 defined), paired bootstrap by source, and an error-group report in one command. Write outputs to small files only.
- **INF-3:** run **D-FIT** (main FT on 100 of its own train sources, gold text, Mac MLX; about 1 h) once ARCH approves T-001. This test is cheap and decisive for B1.

### Phase 2 — Decisive tests (ENG runs, ARCH reviews; about 3–4 days)
- Run the approved tickets in expected-value order. Each big bet first gets its cheap decisive test. Expand to the full test only if that passes.
  - **B1:** D-FIT first. Then full SFT with the corrected render on all train sources and steps (+ R3/R4 only if a separate ticket approves them), 2–3 epochs, LoRA or full per the dossier.
  - **B2:** a teacher pilot on 50 train environments. Measure the verified-yield rate and diversity, then scale up.
  - **B3:** constrained IDs and enums on gold text.
- A "train full" is permitted **inside an approved B1 or B2 ticket**; the user authorises this through v13. The per-ticket GPU budget is in section 5.
- Kaggle confirmation follows the v8.2 routing: Mac screens, Kaggle confirms. Batch the control and ≤ 3 variants in one notebook.

### Phase 3 — Lock the pipeline (both sessions; about 1 day)
- Combine the kept bets in one ticket and run it on the full dev panel and on Kaggle audio 152, paired against BEST.
- **ENG** promotes BEST only per the rules in section 2, then builds the public 634 submission (≤ 2 per day), the notebook and Docker. Record the A30 latency if access exists; otherwise label it "unverified".
- **ARCH** finalises `PIPELINE-SPEC.md` as **v13-LOCKED**, with every step sourced and every decision linked to DECISIONS.

### Phase 4 — Team split (ARCH writes, ENG reviews)
Write `docs/team/WORKSTREAMS.md` (English, ≤ 3 pages). It has 4–6 workstreams: data and synthetic, training, agent and controller, ASR, evaluation and release. Each workstream lists: owner (left blank for the user), scope, interfaces (files and APIs), current status, next 3 tickets, acceptance criteria and how to run its tests. The team must be able to work in parallel without coordinating with Codex.

Send the user a Vietnamese message (≤ 12 lines) at the end of each phase. Stop after Phase 4 and wait for the user.

## 5. Budgets and safety

- **Kaggle:** pool acc1–acc8 (acc6 per claims), claim with the v7.2 mkdir/atomic flow, ARCH ≤ 2 accounts, ENG ≤ 4 accounts. Weekly quota resets on 07/11 07:00 VN.
  - Per ticket: decisive test ≤ 3 GPU-h; full B1/B2 ≤ 20 GPU-h each; teacher generation ≤ 25 GPU-h total.
  - Everything stays private. Remind the user to share with the group **"Zalo AI Challenge 2026"**.
- **Mac:** one model job at a time (`outputs/handoff/mac-model.lockdir`), at most 2 h per hold.
- **Disk:** follow `disk-policy.md` (200/120/60 GiB). Teacher outputs are stored as compact JSONL; never keep intermediate checkpoints locally; back up to Google Drive per policy.
- **Data:** train and selection use only the train partition and train-heldout. dev-A is used for decisions only through pre-registered tickets, and the number of dev-A looks per ticket is recorded. Never use dev-B, validation or public for selection (dev-B and validation only in final checks, as before). No labels on Kaggle beyond input + audio + environment. Synthetic data only from **train** environments and tools.
### 5b. Limits removed (06/11, user decision)

The user removed the run limits so that both sessions can work at full speed. **This section overrides any cap written elsewhere in this file** (per-ticket GPU budgets, accounts held per session, GPU totals, Mac hold time, disk added per session, retry counts, phase deadlines, stop-loss, and the "≤ 6 tickets running" rule).

- Use as much Kaggle quota and as many accounts as is useful. Run as many tickets in parallel as the hardware allows. Retry or iterate whenever evidence justifies it.
- Phase dates are **targets only**. Hand-in still has to happen before the 16/11 freeze.
- The ticket process stays in place: sources, mechanism, pre-registered criteria, ARCH review, decisions log. It is a working method, not a limit, and the user wants every decision verified.

**Only these safety essentials remain:**
1. **One GPU job per Kaggle account, with the claim lock (v7.2).** Kaggle itself allows only one job per account, and the lock is what prevents the sessions from overwriting each other's jobs.
2. **One model job on the Mac at a time (`mac-model.lockdir`).** Two models at once exceed the 36 GB of RAM and crash both runs.
3. **Disk:** stop new Mac work below 60 GiB free. Never delete the BEST models and artifacts, data, `.git`, `.worktrees`, tokens or `.venv`. The protected paths in `disk-policy.md` still apply. A full disk kills every running job.
4. **Competition legality:** data partitions (no dev-B, validation or public for selection, no labels on Kaggle), model and parameter limits, models released before 26/10/2026, no external model at inference. Breaking these disqualifies the team.
5. **Irreversible or outward actions:** no merge to `main`, no force-push, no spending, no portal submission. Everything on Kaggle stays private, and the user shares it with the group "Zalo AI Challenge 2026".

- **Not allowed:** merge to `main`, force-push, spending money, portal submission, helpers or subagents, browser control, absolute paths in committed files. Run unittest + Ruff before every code commit. The model and parameter audit is repeated for every changed artifact.

### 5c. Automatic private ZAIC sharing (06/11, standing user instruction)

This supersedes the older manual group-sharing reminders above. Use Kaggle API/SDK with separate external credentials per account and verify the authenticated resource owner. After every private notebook push or dataset creation/version, immediately grant **Zalo AI Challenge 2026** (group ID `5572999`) Editor access for both resource types, preserving existing principals and ownership. Read IAM and metadata back to confirm group access and private status; save receipts. Existing valid credentials do not require another permission request or browser step. Follow `kaggle/ZAIC-SHARING.md`. Scope is the exact ZAIC resources being created or updated; portal submission remains with the user. Sharing does not authorize another job or change a ticket's execution gates.
