# R9 — input-mode balance, queued after R1–R7

Measured on train-only whole main trajectories: global61/771 no-call7.91%, but ASR30/78=38.46% and gold31/693=4.47%. The raw old complete-ASR exposure pool already has71/119 no-call; this is selection bias, not an observed model mechanism.

Source: Geirhos et al. (2020), [Shortcut Learning in Deep Neural Networks](https://arxiv.org/abs/2004.07780), describes shortcuts that fail to transfer. Hypothesis only: unintended mode/no-call correlation may encourage empty behavior.

CPU control: existing global-balanced E5 main771 trajectories. Alternative: call `r11_render_training.balanced` separately on gold and real-ASR groups using frozen train72/911. Preserve every nonempty exposure, whole trajectories, total771 and no-call61; only redistribute the no-call sources across modes. No dev data or new ASR generation.

CPU acceptance: every original hash valid, all710 nonempty exposures unchanged, each mode's empty prevalence within one trajectory of train, no heldout overlap, render full exact inference prompts/masks. Keep this as an alternative recipe, not a proven improvement.

Future model test, only after main R3/R7 and prompt freeze: same main checkpoint/seed/optimizer/token budget, global versus mode-balanced main exposure while other augmentation matches. Retain on heldout150 agent only when paired CI95 lower bound>0 and false-empty does not increase. No full training; no extra pilot budget beyond v11 without revising the plan.
