# R8 — threshold tool sets (CPU probe while R1 runs)

Measured issue: R1 fixed top24 retains about76% of the available schema despite97.39% heldout tool recall. Main wrong-tool42/152 motivates testing a smaller set; no gain is assumed.

Source: Angelopoulos, Bates, Fisch, Lei, Schuster, ICLR2024, [Conformal Risk Control](https://proceedings.iclr.cc/paper_files/paper/2024/hash/f3549ef9b5ff520a7e41ff3cc306ab2b-Abstract-Conference.html). Controls expected bounded monotone loss. It does not guarantee every sample retains every needed tool, and it does not control agent score.

- Reuse frozen R1 classifier trained911, never refit from dev.
- Hash-sort heldout150 using R11-CRC split salt; first75 calibrate, remaining75 audit. No dev-A reads in this probe.
- Threshold score sigmoid at a fixed201-point grid0..1. Always keep safe ask and the existing train-derived read expansion.
- Calibration chooses the largest threshold with corrected mean per-nonempty-sample missing-tool fraction `(sum(loss)+1)/(n+1) <= .05`.
- Control: frozen top24 on the exact same75 audit samples. Gate: audit micro and macro recall>=.95, mean available-schema fraction<=1/3 and mean size smaller than control.
- Treat findings as exploratory empirical evidence: heldout was selected by prior training exposure, and this chat has explored it already; no exchangeability/generalization guarantee is asserted.
- If CPU gate fails, stop this variant. If it passes, queue a new Mac agent screen after R1–R6 obligations; gold delta>=1 before audio, then usual delta/CI/empty gates. No change to current R1clf24 run, BEST or Kaggle.
