# v23.2-B: keep the ASR lane busy until the Sun 18:00 freeze (addendum to v23-B + v23.1)

Reviewer note, Fri 13/11/2026 22:50 VN. Save as `research/lifemate/codex-v23.2-B.md`, one line in `B-NOW.md` ("v23.2-B active"), read it after §R of `codex-v23-B.md`. Everything in v23-B and v23.1 stays. **No packaging** (unchanged). Adoption rule unchanged: same LLM C2-c1178 α1, only the ASR changes, public ≥ best + 0.3.

## Order of work (B1–B3 of v23-B and the v23.1 W-PL public file keep priority)
1. **W-PL public file** (`v23b-c1178-wpl-public-01`, running on acc20 since 22:11): collect and hand over as soon as it ends; report empty count, slowest-sample ASR time on T4, and whether the A30 30 s limit holds (T4 time / 2.5 + LLM time).
2. B1 is READY (5,036 clips, CER 6.19 %). Lane C uses it for train-clip ASR confusions; nothing for you to do except keep the file path stable.

## B7. Augmented W-PM → `v23B-B7.done`
**Already running on acc19** (C's `scripts/c_train_augmentation.py`; e1 dev CER 8.00 %). Continue it; at each epoch end record dev CER and empties. If a checkpoint reaches dev CER ≤ 6.02 % (W-PM e6) with no rise in empties, make **one public file** with C2-c1178 α1 + that checkpoint the same night/morning. If it is adopted on public, its all-clips version replaces plain B4 (Sat 07:05 or as soon as the account frees). The intended all-clips recipe for reference: same as B4 (PhoWhisper-medium full FT from the **original** checkpoint, all 5,036 train clips, the winning schedule) **plus on-the-fly augmentation**, train clips only:
- random gain −20…+6 dB (≥ 15 % of clips quiet: −20…−12 dB), speed perturbation 0.9–1.1 (pitch kept), SpecAugment (2 time masks ≤ 40 frames, 2 freq masks ≤ 15 bins), additive noise at SNR 20–35 dB on 30 % of clips (noise from silence segments of train clips or synthetic pink/white noise; no external dataset unless its licence is clear and recorded), light reverb (RT60 0.2–0.4 s) on 15 %.
- Use C's exact recipe if `C2B.json → dataset_proposals` has one (C1b(i)); otherwise the one above.
- Sanity as B4 (20 public clips give non-empty Vietnamese text, decode time unchanged). Export private dataset + sha256 → `B2A.json → asr_aug_candidate`. **One public file** with C2-c1178 + this ASR (target Sat late evening / Sun morning).
- Purpose: the user's priority clusters (quiet speech, disfluency, regional accents) and robustness; it can only be judged on public.

## B8. W-PL on all clips (conditional) → `v23B-B8.done`
If the W-PL public file (v23.1) is adopted (≥ best + 0.3) **and** its A30 latency estimate fits: train W-PL on all 5,036 clips with its winning schedule (as B4 for W-PM) on the first free B account; public file before Sun 15:00. Otherwise close W-PL in one line.

## B9. Synthetic vocabulary audio (optional, only if an account is idle ≥ 6 h on Saturday) → no marker
Goal: teach the ASR the new apps' words (brands, products, stations, tickers, venue names) that no train clip contains. Input: the teammate's **accepted synthetic sentences** (`outputs/handoff/v22/synth/accepted/`, from lane C; program-generated, no test data). Steps: pick a Vietnamese TTS model with a licence that allows this use and a release date before 26/10/2026 (record both; if unclear, skip B9); measure TTS throughput for 10 minutes (stop if < 600 clips/hour); synthesise ≤ 3,000 short clips with ≥ 4 voices; continue the best W-PM for 1 epoch on train clips + TTS clips (TTS ≤ 20 % of the mix, plus augmentation); dev CER must not rise > 0.2 points; one public file before **Sun 15:00**. Lowest B priority; drop it the moment it threatens B4/B7/B8 or the freeze.

## Account use (from Sat 07:05)
acc18, acc19, acc20: B4 (W-PM all clips), B7 (augmented), and W-PL/B8 or C's GPU requests. An account idle ≥ 1 h with no runnable B step runs C's queue (`C2B.json`) or B9. Public runs for B's ASR files may use A's eval pool only when A's `PUBLIC.md → upload next` list has a free slot; ask in `B2A.json → eval_request`.

## Calendar additions (VN)
| Time | Must be true |
|---|---|
| Sat 00:30 | W-PL public file handed over |
| Sat 07:35 | B4 running; B7 checkpoint public file launched if it passed dev |
| Sun 10:00 | B4 and B7 public files handed over |
| Sun 15:00 | last ASR public file (B8/B9) handed over |
| Sun 18:00 | `asr_ship` written (unchanged) |
