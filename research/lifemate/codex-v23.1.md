# v23.1 (A and B): use idle acc18/acc20 now (addendum; paste into A and B)

Reviewer note, Fri 13/11 22:05 VN, after reading A-NOW, B-NOW, C-NOW, claims and RESULTS. Save as `research/lifemate/codex-v23.1.md`, one line in A-NOW and B-NOW, read after §R. Everything else in v23-A/B stays. **No packaging** (unchanged).

## Facts
- acc18 and acc20 (B) are **idle** since ~21:40; their Friday quota expires Sat 07:00.
- B planned the W-PL public run "from Sat 00:00". Making a file is not submitting it; there is no reason to wait. W-PL epoch 4 has dev CER **5.52 %** (W-PM e6 6.02 %, e4 6.63 %), total params 5,954,729,216 (< 6B), T4 2.65 s/sample.
- A's F3 public p1 has no account (acc12 has 0.7 h).

## B, now
1. Live quota of acc18 and acc20.
2. **Launch the W-PL public file now** (C2-c1178 α1 + W-PL e4, p0+p1 on both GPUs of one account, the one with more quota; 50 s watchdog). Validate, PUBLIC.md row, one line to the user (path, empty vs 65/60). Adoption: public ≥ best known + 0.3 → `asr_final`.
   Note the time budget: W-PL is ~1.7× slower than W-PM on ASR; report the slowest-sample time so the A30 30 s limit can be judged.
3. **Release the other account to A now** (`B2A.json → released_to_A`, until 06:30) for F3 public p1.
4. Augmentation on acc19 continues; B4 at 07:05 as planned.

## A, now
1. When B releases acc18 or acc20: run **F3 public p1** there immediately (live quota check first).
2. Then F5 public as planned, on the first free account with ≥ 4 h.
3. Nothing else changes.
