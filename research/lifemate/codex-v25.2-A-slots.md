# v25.2 follow-up for lane A (Sun 15/11/2026 00:20 VN)

Scores: **F4-final 54.46** (new BEST, + 2.11), **F4syn-final 53.99** (+ 1.64). Both above 52.35: the F4 line is trusted, F4-final is TOP. The same text is in §4 of `research/lifemate/codex-v24-A.md`, marked **[v25.2]**. Nothing that is running restarts.

1. **Make `soup(F4-final, F4syn-final)`** (uniform) as a public file now, on the first free eval pair. Same lineage, both scored, 0.47 apart, only 56 % identical to each other, so it has more room than soup(F4, F4s) (71.6 % identical to F4-final). It needs no Docker change.
2. **CN-4 is now conditional on CN-3.** The user uploads F5-final first.
   - F5-final ≥ 53.46 (within 1.0 of F4-final) → CN-4 = F5syn-final, as planned.
   - F5-final < 53.46 → CN-4 = the best ready F4 soup: soup(F4-final, F4syn-final) if its file is ready by Sun 10:30, else soup(F4, F4s). Reason: the F5 line is then behind, and a soup scored on Sunday lets B pre-build S2 with it Sunday night, which matters because Monday has a single Docker test.
   Say this plainly in the Sun 07:30 list.
3. **CN-5** stays F4-c if its pilot passed (live pilot 78.91 vs 77.76).
4. Write `A2B.json → best_llm_now` = F4-final now (54.46 ≥ 52.85); update it if a soup or F4-c scores higher.
5. W2b (Sun ≤ 12:00): TOP = the highest-scored F4-line file at launch. The SYNTH effect on the F4 pair is − 0.47, inside noise: unless the F5 pair says otherwise, run one arm with SYNTH and one without, plus seed 2 of TOP's recipe for a soup.
6. Not adopted, do not spend time on it: fallback or voting ensembles of several models at inference.
