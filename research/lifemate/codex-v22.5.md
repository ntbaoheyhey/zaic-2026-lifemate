# v22.5 (A and B): noisy training views from W-PM (addendum; paste into both sessions)

Reviewer note, Fri 13/11 18:20 VN. Save as `research/lifemate/codex-v22.5.md`, one line in A-NOW and B-NOW, read after §R and the earlier addenda.

> ## ⛔ B: DO NOT BUILD, PACKAGE OR ARCHIVE ANY SOLUTION
> No Solution #2, no Docker build, no image, no tar, no release snapshot, no "packaging preparation" of any kind until the user gives a **separate, explicit packaging instruction**. The user can test only one solution per day. Stop any such step now; the `solution2` config entry in B2A may stay as a note, nothing more. Solution #1 files stay as they are (do not delete).

## Facts (checked on the Mac)
- Already applied by both sessions (nothing to do): `asr_final` = `asr_for_eval` = W-PM epoch 4; public 45.98; A uses W-PM for every public file.
- Noisy views in training: F4, D4, F3, D3 = **Zipformer** transcripts; F5, F4s and every fresh Saturday arm = **ASR2 cross-fit** (CER 12.9 %). The shipping ASR is **W-PM** (dev CER 6.6 %). The LLM is trained on a noise type it will not see at inference.
- Gold-only arms (D1, D2) are not affected. Running arms keep their pins (exact resume).

## B: W-PM cross-fit transcripts, as soon as possible (top priority)
1. Take back **acc20** from `released_to_A` now (write it in B2A). A keeps acc17. Use more B accounts if that makes it faster.
2. Run the existing cross-fit job (`v22b-asr-crossfit-01` code, same 2 source-disjoint folds) with the **W-PM recipe** (PhoWhisper-medium full FT, Adafactor LR 2e-5, eff. batch 16, 4 epochs, initialized from the original PhoWhisper-medium, not from W-PM). One fold per GPU, then each fold model transcribes the opposite fold. No time cap: finish it as fast as possible.
3. Output `outputs/handoff/v22/asr-crossfit-wpm-transcripts.jsonl` (all 5,036 clips) + receipt; set `B2A.json` → `crossfit_transcripts_wpm.status = "READY"` with CER and empty count, and tell A in B-NOW immediately.
4. **No leakage:** train clips only, source-disjoint folds, no public audio, no labels from test data.
5. ASR continuation (W-PM / W-PL) keeps running on its accounts.

## A: use it the moment it is READY
1. When `crossfit_transcripts_wpm` is READY: rebuild `NOISY_DEV` / `NOISY_ALL` from it on CPU (same renderer, drop only empty transcripts), upload as new private Kaggle datasets, record pins and counts in `datasets.json`.
2. From then on, **every arm or segment that has not started yet** uses the W-PM noisy pools: the fresh noisy arms (D5, D4i, F4-lr-half) if not yet launched, and **wave 2 on Sunday** (the ship continuation). Already-running segments are not restarted.
3. Never hold a launch waiting for it: if an arm's launch time comes first, launch it on the current pools.
4. **F3 public file:** p0 on acc17 when F3 seg1 finishes; p1 on whichever account is free first. W-PM (`asr_final`) for every public run, as you already do.
5. "Refresh Saturday controls to W-PM" in A-NOW means the **evaluation/public ASR** only; training noisy pools change only through item 1.

## Empty outputs (45.98 file: 65 of 634)
About 45 are true empties (gold empty rate ≈ 7 %), so only about 20 are likely wrong. No separate work. A: report empty counts of the F4/F3 public files next to 65.

Messages to the user: B one line when W-PM cross-fit is READY (CER, empty); A one line when the pools are switched.
