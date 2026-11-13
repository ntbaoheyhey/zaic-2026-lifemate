# v22.3-B: no idle time until Sat 07:05 (addendum to codex-v22-B.md)

Reviewer note, Fri 13/11 15:40 VN. Save as `research/lifemate/codex-v22.3-B.md`, one line in `B-NOW.md`, read after §R on every resume. Everything not changed here stays as written.

## Facts (do not re-derive)
- Solution #1 (C2-c1178 α1 + ASR2) is built, sealed, archived (13.27 GiB, `outputs/release/v22-solution1/`). Good. Waiting for the user's upload does not block anything below.
- ASR is still the largest loss. W-PM (PhoWhisper-medium full FT) reached dev CER **6.63 %** at epoch 4 and was still falling (7.48 → 7.20 → 6.63); ASR2 is **12.9 %**. Paired A152@50 with C2-c1178: W-PM **48.32** vs ASR2 46.86 (+1.47, 0 timeouts). W-PL (PhoWhisper-large) was 8.64 % after only **1** epoch.
- The "+2.0 on A152 to promote" rule came from the reviewer and is **replaced**: A152 has 152 samples and has repeatedly failed to predict public. From now on **public decides the shipping ASR**.
- Quota resets Sat 07:00 VN; hours unused before then are lost. B has run nothing since about 15:20 while acc17–acc20 are B-reserved.

## Do now, in this order (write intent in B-NOW, then push)
1. **Live quota of acc17–acc20** (Kaggle API) → `outputs/handoff/v22/quota-B-fri-1540.json`. Any B account you will not use before 06:30 Sat: write it to `B2A.json` → `released_to_A` with its hours.
2. **Public file: C2-c1178 α1 + W-PM** (best epoch), p0+p1 on two B accounts, 50 s watchdog, same inference path as Solution #1 except the ASR. Validate with the kit and hand it to the user in one line (path, empty count, why: "same LLM as 35.50, only ASR changes"). **If its public ≥ 35.50 + 0.5, W-PM becomes `asr_final`** in `B2A.json` and the candidate ASR of Solution #2; otherwise ASR2 stays.
3. **Keep training ASR on the remaining B accounts until 06:30 Sat** (≤ 11 h, exact resume, best-CER checkpoint kept): **W-PL** 3 more epochs; **W-PM** 2 more epochs at half LR. Record dev CER per epoch in RESULTS. At 06:30 write the best checkpoint of each to `B2A.json`; the next paired A152 + public run happens on Saturday with A's eval pool.
4. **Solution #2 path:** make the Docker build take `(llm, asr)` from one config file so a swap is a config change. Dry-run the build (CPU, no full archive) with `C2-c1178 + W-PM` so a Solution #2 with a new ASR or a wave-1 LLM can be built in ≤ 3 h on Sunday/Monday. Do not touch the sealed Solution #1 archive.
5. Disk: 289 GiB free is fine; keep the Solution #1 tar and image; no new cleanup work tonight.

## Rules for the night
- Poll every 15 minutes; collect within 30 minutes; no sleeping while an item above is runnable.
- No new ASR families, no new gates. Message the user only for: public file ready, new best, Solution #2 ready, blocker. Vietnamese, ≤ 8 lines, prefix `[B]`.
