> SUPERSEDED by v20. Follow `research/lifemate/codex-v20.md` and `research/lifemate/V20-NOW.md`; this file is history only.

# LifeMate v19.3 — no-stop fix + critical path to R2

Add-on to codex-v19.2b-main.md (+ v19.1 loop). Written 10/11 13:25 VN. Where they differ, this file wins. Save as `research/lifemate/codex-v19.3-no-stop.md`, add it to the schedule's read list and one line at the top of V19-NOW, commit. Messages to the user: Vietnamese, ≤ 6 lines.

## 0. Audit of 12:44–13:15 (good work, keep it)
6 commits: v19.2a done, U2 1950/1950 executed, audits 20/20, U11 120 frozen, E2 recorded. Verified in V19-NOW, RESEARCH-QUEUE and BOARD. Two weaknesses: (a) only 719 unique requests from 1900 tasks and U11 shares all ~50 template families with U2, so U11 would measure template memorisation, not generalisation; (b) the critical path (R2 trainer accepting synthetic data) has not started and GPUs sit idle except acc10.

## 1. Why you stop, and the rule
You end the turn right after sending the user a status report ("Tiếp theo: … chưa mở GPU mới"). **A status report is not an end of turn.** After any message to the user, immediately continue with the next queue item in the same turn. A turn may end only when (a) context is above ~85 %, or (b) every queue item is blocked on the user. Waiting for acc10, "no GPU eligible yet" and "next check at 13:30" are never reasons to end. If the turn does end, the 15-min heartbeat must resume from V19-NOW "Next 1" without asking anything.

Report to the user only for: public file ready, new BEST, a user decision, or a hard blocker. No progress-only reports.

## 2. Work order (critical path first; do them in this order, continuously)
1. **R2 trainer (CPU, now):** extend the trainer to accept the native-decision synthetic format (the census already has 5170 decisions / 7.66M tokens). Unit tests + one tokenisation/loss-mask parity check on 20 rows. This is the blocker for everything that follows.
2. **Template-family hold-out (CPU, 30 min):** assign each U2 template family to TRAIN or HELDOUT (~20 % of families per app, all 11 apps). Rebuild U11 as U11-fam = 120 tasks only from HELDOUT families; drop HELDOUT families from the R2 mix. Pre-register in BOARD; the old U11 stays as "seen-family" diagnostic only.
3. **U11-fam calibration (≤ 0.5 GPU-h, launch as soon as step 2 is done):** a100 / a050 / a035, strict a100 < a050 < a035 required. If it fails, U11 can't select models and R2 is gated on A152 + public only.
4. **Paraphrase diversity (≤ 1 GPU-h, parallel with 3):** offline Qwen3-14B rewrites the Vietnamese request of each TRAIN-family U2 task into 2 natural spoken variants (gold calls stay program-built; reject variants that drop or change any slot value by exact string check). Target ≥ 3000 unique requests.
5. **R2 pilot (≤ 4 GPU-h, pre-registered):** base + LoRA all layers on {train complete trajectories + U2 TRAIN families + paraphrases + B1 if passed}, source-balanced; WiSE-FT α ∈ {0.35, best low-alpha}. Gate: U11-fam ≥ a035 + 10 (if calibrated), A152 ≥ 34.39, then one public file ≥ 33.25 (+ replication for +0.6..1.2). **Launch target: tonight 10/11 before 22:00 VN** (hard latest 11/11 18:00).
6. In the gaps: collect acc10 low-alpha when done (one message with 2 public files), B1 replay 20, then v19.1 queue (B3, B5, E1).

## 3. Unchanged
≤ 4 GPU jobs, each justified in BOARD; no closed diagnostics; no per-ID rules; no packaging before 14/11 12:00; R3 launch by 12/11 12:00.
