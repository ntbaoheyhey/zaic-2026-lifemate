# R10 — Whole-trajectory coverage after length filtering

Measured: R4 selected 1524 trajectories before cap8072; 324 overlong; 1181 remain after balancing. Two tools disappear entirely: email.send and ewallet.pay_qr. Both also have zero exposure in the rendered main pool. This measures training exposure, not downstream performance.

Source: Xie, Santurkar, Ma, Liang (NeurIPS 2023), [DSIR](https://papers.neurips.cc/paper_files/paper/2023/hash/6b9aa8f418bde2840d5f4ab7a02f663b-Abstract-Conference.html), studies selecting pretraining data to match target distribution. Applying a coverage audit to LifeMate SFT is a hypothesis; no DSIR accuracy claim transfers.

CPU control: existing R4 E5 1181 whole trajectories, 93 no-call, cap8072. Probe: inspect every already replay-verified raw R4 variant containing the lost tools, rendering with identical E5 bank and source-family exclusion. No heldout/dev data, no changed prompt, no truncation, no model loaded.

CPU acceptance: at least one complete alternative per lost tool under cap8072; if any exist, prepare a separately named recipe with identical total and empty counts and no loss of current tool coverage, revalidate all prompts/targets/masks. If none fit, stop this alternative; context expansion or prompt changes need a separate runtime/agent test after R3/R7.

Model comparison is queued after R3/R7 and prompt freeze, within the existing pilot budget, with same initial checkpoint and training token budget; keep only on heldout150 agent paired CI95 lower bound>0 and no increase in false-empty. No new training launch is implied by this CPU audit.
