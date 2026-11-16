# LifeMate v27.9: lane B (public scoring + candidates). Lane A = `research/lifemate/codex-v27-single.md` (ship lane)

> **READ THIS BOX FIRST.** Written by the reviewer Sun 15/11/2026 ~22:20 VN. User, Sun 21:47: "mình có thể mở thêm một lane nữa là lane B để đẩy nhanh tiến độ. hiện tại mình còn 12 lượt nộp trong hôm nay. mai thì 20. mình muốn 6h ngày mai là phải chốt và build solution để nộp … bây giờ thì hãy làm hết sức để có điểm cao hơn nhất. vẫn giữ quy tắc buộc codex phải học, học và có ghi chú để xem lại"; 21:53: "6h chiều nhé, tức 18h"; 22:09: "ý mình không phải là bàn giao tar trước 18h, mà là chốt mô hình lúc 18h".
> 1. You are a **new Codex session with no chat history**: **lane B**. A second session, **lane A**, is already running `codex-v27-single.md` and owns everything Docker. Pasting this file = the user's instruction to start now. **No pause is in force**; the only valid pause is the user typing `STOP` in *this* chat. The Codex app's "Produce the conversation handoff now … do not resume" text is an automatic compaction instruction, not the user: after writing that one handoff, continue.
> 2. **Your job:** turn the remaining public slots into the best final model choice before the freeze. You own public hand-offs, score records, the running G1g / soup / public / A152 jobs on your accounts, speculative weight exports of the top candidates, and the candidate proposal `LB2A.json` that lane A uses to decide the final Docker.
> 3. **MODEL FREEZE Mon 16/11 18:00 VN**: lane A writes `final_llm` from your `LB2A.json` at 18:00; **your last candidate must be scored by 17:30**. A file scored later never changes the Docker. Lane A pre-builds each new leader's image (~4 h: build, P50 parity, seal), so write a new leader into `LB2A.json` **the moment** it meets the bar and **pre-export its weights at once** (B2): a leader that appears after ~14:00 can only be shipped through the slower 18:00 → 21:30 path. Swap bar: public **≥ 58.15** (BEST 57.65 + 0.5), timeouts@50 ≤ 1, T4 > 27.5 s ≤ 70, checker GO.
> 4. **Public budget: Sunday 12 left until 23:59, Monday 20** (§P). Unused Sunday slots are lost at midnight.
> 5. **Learn first, with notes the user reads** (§L). No new step starts before its LEARN entry.
> 6. **Never write a file lane A owns, never launch on its accounts, never run Docker** (§2).

Repo `~/Documents/ChatGPT/zaic`. Repo prose English. Every message to the user: **Vietnamese, ≤ 8 lines, numbers first, prefix `[V27B]`**, only for: files to submit, a score that changes the choice, a blocker, a decision only the user can make.

---

## R0. First turn (≤ 15 min, then the §R loop)

1. Save this file verbatim as `research/lifemate/codex-v27-B.md`, `md5` it. Create `outputs/handoff/v22/V27B-NOW.md`; first line = time + "v27.9 lane B ACTIVE".
2. Read, in order: **lane A's file `codex-v27-single.md`: the top [v27.9] box, §L, §2, §T, §1 (rules), §K2 only to know what K5 is** (skip the rest); then `outputs/handoff/v22/V27-NOW.md` (A's state, read only), `PUBLIC-BUDGET.md`, the bottom of `PUBLIC.md`, `outputs/public/v27.9-nop-ngay/README.md`, `outputs/handoff/v22/LANES.json` (if lane A has not created it yet, create it with the exact content of A's §2), every claim on your accounts in `outputs/handoff/kaggle-claims.json`. Competition / kit / Kaggle-helper facts: §0 of `research/lifemate/codex-v24-A.md` (facts only).
3. **One schedule in this chat:** every 15 min "read outputs/handoff/v22/V27B-NOW.md and research/lifemate/codex-v27-B.md §R, then continue", named `lifemate-v27-lane-B`. Never pause, edit or re-enable lane A's heartbeat `lifemate-v27-m-t-phi-n-m-i-15-ph-t-2`.
4. Git: `git worktree add .worktrees/lb -b codex/v27-lb` from `main` HEAD (if it exists, reuse it). Your new scripts live there; you **run** existing repo helpers read-only from `main` (launch/collect/claims/validator/counters/A152/soup/export) and never edit `src/lifemate/*`, the ship worktree or `main`. Controller `453ae9f1` and VK2 source `f616445c` are frozen.
5. Live refresh of **your** accounts only (§2): Kaggle status of every claim, weekly quota; Mac disk. Write the account table to `V27B-NOW.md`. Then B1 → B2 → B3.

**State at Sun 21:50 VN (reviewer audit; verify live):**
- **BEST public 57.65 = G1d-first** (c360, F5-final init + frozen W-PL all5036 e4 + recovery+date_table cap3 on `453ae9f1`). Other scored: G1a-mid 56.00, CN-4 55.62, F4 token-recovery 55.60. Lane A is building **S3 = G1d-first** as the default final (parity jobs running since 21:01–21:43).
- **8 checked files handed by the reviewer at ~21:55** in `outputs/public/v27.9-nop-ngay/` (01 G1d final, 02 G1d c1440, 03 soup(G1a,G1b), 04 soup(G1a,G1c), 05 G1c final, 06 G1a final, 07 G1b final, 08 G1f final; sha256 in its README). All had checker GO + kit READY but were held by the old §P identity/counters rules. They count against Sunday's 12 when the user reports them → **4 Sunday slots left after them**.
- Identity (same final state) to G1d-first: G1d final 88.3 %, G1d c1440 89.3 %, every F4-init file 74–76 %. Timing on own public run (timeouts@50 / T4 slow): G1d final 0/64, c1440 1/64, soup(a,b) 0/60, soup(a,c) 1/?, G1c final 0/59, **G1a final 3/66 (fails the ship timing gate)**, G1b final 0/62, G1f final 2/69 (fails). Matched A152 deltas: soup(a,b) +5.53, G1a +5.10, G1c +4.63, G1b +4.49, G1f +3.86, G1d final +3.35, c1440 +3.05.
- **Your accounts' jobs** (model freeze Mon 18:00, so G1g final and its soups CAN ship if scored by 17:30): acc16 `v26a-g1g-first-public-01` RUNNING (since 18:46); acc18 `v26a-soup-g1d-first-final-public-01` RUNNING (since 18:53; its A152 on acc15 is done, collect the receipt); acc20 `v26a-g1g-final-01` training, hard end Mon 02:00; acc9 soup(a,c) public already collected + delivery receipt (verify, then free); acc1 idle (G1e = binding NO-GO: **close G1e**, write why); acc8 idle (3.36 h quota), acc17 idle (4.93 h), acc21 idle (13.3 h). Quotas as of 21:45.

---

## R. Loop (every heartbeat, every restart, after every autocompact)
1. Time first in `V27B-NOW.md`; if the previous time is > 30 min old write `heartbeat_gap` and re-create the schedule.
2. Read `V27B-NOW.md`, `LANES.json`, `A2LB.json` (lane A's requests), the user's new messages, then do every §B item whose time has come and the first open item.
3. **No waiting turns.** A turn ends only after something was started, collected, checked, handed or recorded. If blocked, do the next unblocked item and write the blocker.
4. **No idle account of yours until Mon 17:30** (jobs that can be scored before 17:30: B2, B3, B4, or loans to A for leader-image parity, B5); after 18:00 lend all to A. If none exists, write "held for B5 loan" in the table; that is allowed.
5. Claims: session name `V27LB`, job prefix `v27lb-`, only via `scripts/kaggle_claims.py`. Adopt the `V26A` claims on your accounts (collect and close them under their own session name if the helper requires it). Never touch a claim of lane A.

---

## L. Learn first, then do (user rule; strengthened in v27.9)

Before anything **new** (a script, a launch type you have not run in this repo, a selection rule, a fix for an error):
0. **Write the LEARN entry before the first command of that step.** A step with no earlier LEARN line is not allowed to launch or to be marked GO.
1. **Our own record (≤ 5 min):** `RESULTS.jsonl`, `PUBLIC.md`, `outputs/handoff/v22/*` receipts, `v27-LEARN.md` (lane A's), the v20–v27 prompts. Never repeat a closed experiment (A §1 closed list).
2. **Official docs (≤ 10 min):** Kaggle API/CLI, transformers/peft, the kit README/validator. For an error: full log → docs / issue tracker for the exact message → written diagnosis → at most one retry.
3. **Papers / primary sources (only for a modelling or selection choice, ≤ 15 min):** ≥ 2 primary sources incl. counter-evidence, the exact number you rely on and whether it transfers (e.g. model soups of same-init fine-tunes: Wortsman et al. 2022 "Model soups"; noisy leaderboard selection / winner's curse: e.g. Roelofs et al. 2019 "A meta-analysis of overfitting in machine learning", or a test-set reuse source). Do not redo what `kiem-chung-huong-rl-v25.md`, `huong-all-in-v26.md` already summarise.
4. **Small check before the full run** (CPU smoke, one shard, dry run of the helper), with a written gate.
5. **Notes:** detailed English entry in `research/lifemate/v27-LEARN-B.md` (what, sources with links/paths, conclusion, gate, then result). For the user, **append one Vietnamese line per entry to `research/lifemate/LEARN-NOTES.md`** with `>>` only (lane A appends there too; never rewrite it): `- [B hh:mm] <việc>: đã học gì (nguồn) → quyết định/gate`, and after the result `- [B hh:mm] KẾT QUẢ <việc>: …`.
Routine proven operations (launch/collect with existing helpers, validator, counters, A152, public shards) need only step 1. Learning never makes a §B time slip.

---

## 2. Ownership (same as lane A's §2; `LANES.json` is the source)
- **Your accounts:** acc1, acc8, acc9, acc16, acc17, acc18, acc20, acc21. Lane A: acc2–7, acc10–12, acc14, acc15, acc19. acc13 excluded. To lend, the owner appends to `LANES.json → transfers`; use a borrowed account only after that line exists.
- **You write only:** `V27B-NOW.md`, `v27-LEARN-B.md`, `PUBLIC.md`, `PUBLIC-BUDGET.md`, `outputs/public/*`, `work/v27/public/*` (new jobs), `LB2A.json`, `C/v27C-*` receipts for public / A152 / soup / G1g / checkpoint bindings, `.worktrees/lb`. Shared: `kaggle-claims.json` (helper only), `LEARN-NOTES.md` (append only).
- **Never write:** `V27-NOW.md`, `v27-LEARN.md`, `outputs/release/*`, `SUBMIT.md`, `A2B.json`, `B2A.json`, `D2B.json`, `A2LB.json`, ship/v26d worktrees, `main`.
- **Mac:** no Docker command at all, no local model load, ≤ 15 GB of new files; if free disk < 95 GiB, write nothing large (lane A may be building). Light CPU Python only.
- **Two-key rule** (A §1): every result is produced in one step and checked in a separate checker step that recomputes from raw files (hashes/bindings, kit validator 634/634, `scripts/v26_counters.py`, timeouts@50, T4 > 27.5 s, A152 unrounded). Verdict in `outputs/handoff/v22/C/v27C-<item>.json`. No GO, no use. No inline nested Python: operations go in `py_compile`-checked files under `.worktrees/lb/work/v27lb/`.

---

## P. Public budget and hand-off rules (replace every older §P / V3 / V8 rule)

`PUBLIC-BUDGET.md` first line: `Sun left N / 12 | Mon left M / 20`, then one row per file (time handed, file, sha256, why, score). Rewrite the header now: Sunday 12 → minus the 8 reviewer files once the user reports them; Monday 20 untouched. A file counts when the user reports a score or says it was submitted.

**Hand a file when:** kit validator 634/634, checker GO on its binding (job → file → sha256 → commit → flags), matched A152 delta ≥ −1.0 vs its parent (or the arm's earlier checkpoint passed), and it is not ≥ 98 % identical to a file already scored. **Void:** the old "< 85 % identical" and "counters no worse than the scored same-init line" holds (they wasted Sunday's slots). Counters, timeouts and T4 are recorded in `PUBLIC.md`, never a reason to hold a public file (they are swap gates only).
**Order:** ship candidates that can still be scored by 17:30 first (F5-init line, then F4-init by A152), then information files. ≤ 4 files per `[V27B]` message, ≤ 1 message per 20 min, each with path, sha256 and one-line reason. Record every reported score at once in `PUBLIC.md` (`[V27B]` row), `outputs/public/<job>.score.json`, `PUBLIC-BUDGET.md`.

**Planned use:**
| When | Files | Count |
|---|---|---:|
| Sun 21:55 (reviewer) | `v27.9-nop-ngay/` 01–08 | 8 |
| Sun 22:00 → 23:45 | soup(G1d-first, G1d-final) public (acc18), G1g-first public (acc16), each the moment its checker GO lands | 2 |
| Sun 23:15 → 23:45 | the last Sunday slots (lost at midnight): next checked unscored files in this order: `v26d-f5-public-recovery-date-v27-01` (G1d's parent with the same flags: what G1 training added on F5), `v26a-g1c-first-public-01`, `v26a-g1b-first-public-01` (`outputs/public/v27.3-nop-ngay/_giu-lai-khong-nop/`) | 2 |
| Mon 00:00 → 17:30 | candidates that can still swap (earlier is better: before ~14:00 lane A can pre-build the image): G1g final, soup(G1d, G1g) (first and final), soup(G1d-first, G1d-c1440), the best new soups from B4, a confirmation file of the leading line | ≤ 14 |
| Mon 18:30 → 23:00 | the final Docker image's own P50 parity output (lane A requests it in `A2LB.json`); S2-pre output only if it differs from CN-4 on > 3 samples | ≤ 2 |
| reserve | the user's own choice | ≥ 4 |

---

## B. Work items (DONE file `outputs/handoff/v22/v27lb-<item>.done`)

### B0. Take over (first turn, R0). DONE when `V27B-NOW.md` has the account table and the heartbeat is active.

### B1. Scores → leaderboard → `LB2A.json` (continuous until Mon 18:00)
As the user reports scores: record them (§P), then rewrite the leaderboard block of `V27B-NOW.md`: every scored file with score, Δ vs 57.65, identity to G1d-first, timeouts@50, T4 slow, A152 Δ, line (F5-init / F4-init), shippable by timing (yes/no). Learn first (§L step 3, ≤ 15 min) on noisy selection: write in LEARN what a +0.5 margin means for files 75 % vs 88 % identical (634 samples, 0.158 pt per sample; differing samples only).
**When a file meets the swap bar** (public ≥ 58.15, timeouts@50 ≤ 1, T4 slow ≤ 70, checker GO on binding): write `outputs/handoff/v22/LB2A.json` = `{"time", "candidate_job", "public_score", "sha256", "binding_receipt", "timeouts50", "t4_slow", "a152_delta", "weights_source", "export_status", "export_job", "checker": "GO"}` and send one `[V27B]` line to the user ("file X = score, lane A pre-builds its image now; final choice at 18:00"). Write it **at once** (lane A starts the swap immediately); update it only if a later file beats it by ≥ 0.5. If two files meet the bar, name the higher one and prefer a soup or a line with ≥ 2 files above 57.65 when the gap is < 0.5. At **Mon 18:00** write the final `LB2A.json` (a candidate, or `{"candidate_job": null, "reason": …}`); later scores are recorded but never written to `LB2A.json`.

### B2. Weight export of the leading candidates (first after tonight's scores, ≤ 23:30; then rolling for every new leader within 30 min)
A pre-exported merge saves ~1 h of the swap path and is required for lane A's rolling leader image. Keep the merged weights of the top two shippable files exported at all times until 18:00. Wait for tonight's scores (≈ 22:30–23:30): export the two best shippable files by public score (if none is above 57.65, the two best by A152 as below). **Learn first (§L step 1, ≤ 10 min):** how lane A exported S3 (`v27b-g1d-first-merge-01` on acc4, receipts under `outputs/release/v27-s3/` and `work/v27/s3-weights-push*.log`, the B22 swap procedure, the TLS-reset diagnosis in `v27-LEARN.md`). Reuse the same helper unchanged (read-only from `main`), with your own job names `v27lb-<cand>-merge-01`, on your accounts with the most quota (**acc21**, then **acc1**), private + organiser sharing as A did. Candidates (shippable by timing, highest A152 / closest line): **(1) soup(G1a, G1b)** (A152 +5.53, 0/60), **(2) G1d final** (A152 +3.35, 0/64, same F5 line as BEST). If the reported scores later show another file is the leader, export that one instead on the next free account. Outputs stay on Kaggle (do **not** download to the Mac; lane A downloads only the chosen one). Checker step: exported weight hashes vs the source adapter + base binding; write `export_status` GO/NO-GO in `V27B-NOW.md` and, for the candidate, in `LB2A.json`.

### B3. Collect the running jobs (at terminal, two-key checker on each)
- acc18 soup(G1d-first, G1d-final) public (+ its A152 receipt from acc15 already done) → hand Sunday.
- acc16 G1g-first public → hand Sunday.
- acc9 soup(a,c): verify the collected file = `v27.9-nop-ngay/04-soup-g1a-g1c.jsonl` sha256, close the claim if any.
- acc20 G1g final (ends ≤ Mon 02:00): collect + checkpoint binding checker, then **at once** its public file (recovery + date_table cap3, same stack as G1d) and A152, on two accounts if the helper supports it, so it is scored by ~06:00. Then soup(G1d-final, G1g-final) and soup(G1d-first, G1g-first) (same F5 init) public + A152. These can ship.
- acc1: close G1e (binding NO-GO, no tested resume path before the cutoff); write why in `V27B-NOW.md`.
No new training arm, no new synthetic data (closed, A §1).

### B4. More F5-line candidates, scored by Mon 17:30 (prefer by 14:00)
The F5-init line leads (G1d-first 57.65 vs F4-init ≤ 56.00 so far). After tonight's scores, learn first (§L step 1 + 3: model soups of same-init fine-tunes, Wortsman et al. 2022; our own soup results), then fill your free accounts with the F5-line files most likely to beat 58.15, in order: soup(G1d-first, G1d-c1440), soup(G1d-first, G1g-first) when G1g-first's binding is GO, another retained G1d middle checkpoint (c720 or c1080, raw GO, sealed plans as for c1440), weighted soup 0.7/0.3 toward the best-scored parent only if a uniform soup of that pair already scored above both parents. Use `scripts/v27a_soup.py` as tested (extend only with tests + separate checker, as lane A did). Every job must be scored by 17:30 to count; do not launch one that cannot. If F4-init files score higher tonight, apply the same order to the F4 line. No new training arm, no new data.

### B5. Lend accounts to lane A (when it builds a leader image; all of them at Mon 18:00)
Lane A needs GPUs for each leader image's P50 parity: lend every account of yours whose job is not needed for a 17:30 score (append to `LANES.json → transfers` with `until`) as soon as `A2LB.json` asks; at 18:00 lend all of them until Mon 22:00.

### B6. After the model freeze (Mon 18:00 → 23:00)
On lane A's request (`A2LB.json → final_parity_file`, after the final tar), check and hand the final image's P50 output as one Monday file. Write `research/lifemate/v27-B-summary.md` by 18:00: every public file with score, what the scores taught (F5 vs F4 init, soups, checkpoints), what was not measured; one `[V27B]` message (≤ 8 lines).

---

## C. Calendar (VN; every line must be true at its time)
| Time | Must be true |
|---|---|
| Sun 22:30 | B0 done (`V27B-NOW.md`, heartbeat, `LANES.json`); `PUBLIC-BUDGET.md` header = Sun 12 / Mon 20 |
| Sun 23:30 | B2 exports launched for the two best shippable files (after their LEARN entry) |
| Sun 23:45 | all 12 Sunday slots handed; every reported score recorded |
| Mon 02:30 | G1g final collected; its public + A152 launched; soups of the F5 line launched (B3/B4) |
| Mon 07:00 | G1g final public handed; B4 files handed as they land (≤ 4 per message) |
| Mon 14:00 | best candidates scored, so lane A can pre-build the leader's image |
| Mon 17:30 | last candidate scored |
| **Mon 18:00** | **model freeze:** final `LB2A.json` (candidate or null); lend all accounts to A until 22:00 (B5) |
| Mon 18:30 → 22:00 | B6: hand the final image's parity output when A asks; `v27-B-summary.md` + one `[V27B]` message |
