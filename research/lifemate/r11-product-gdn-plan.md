# R16 — conditional product-form GDN runtime probe

Trigger: R15 found inaccurate/nonfinite gradients in two unmodified upstream chunk proposals. The modified formula in `scripts/r11_chunked_gdn.py` uses `inverse(I - subdiag(g))` to obtain bounded decay products directly. This avoids log, gate clipping, division and cancellation in log-ratio derivatives, including at zero gates. The remaining chunkwise triangular solve follows adityak74's [MLX-LM PR1870](https://github.com/ml-explore/mlx-lm/pull/1870), pinned head `3b04b9f1992fb83c4210228f7eb1c9dc72827e49`; Apple MIT license is retained in `licenses/mlx-lm-MIT.txt`.

This is our derived hypothesis, not an upstream accepted fix. Installed MLX and every inference entrypoint remain unchanged. The module has no CLI or implicit patch; its explicit context manager affects only the calling process and restores the original function on failure. Masked/vector-gated/decode operations use the original path.

CPU evidence:
- Same nine q/k/v/g/beta/state gradient cases and five actual compute_g/sigmoid parameter cases as R15, same seed/chunk64/tolerance1e-3:14/14 pass, max relativeL2 about9.03e-7.
- Unit tests also verify absent initial state, narrow input contract, masked/vector/decode fallback, and restoration after an exception. No model loaded or Mac lock acquired.

Conditional model experiment, appended after R3 and original R7:
1. Finish all64 R3 sources and inspect R7's existing ladder first. Do not change any completed R3/R7 output. If R7 already makes the intended pilot feasible, defer R16 unless measured runtime still blocks the budget.
2. Pin module, installed GDN source, model/tokenizer and CPU evidence hashes. Acquire the shared R Mac lock with `r11_mac_job.py`, disk≥120GiB, each probe≤900s; no automatic chain.
3. Control: original sequential GDN, frozen-prefix mode, main4-bit, LoRA16/rank4/dropout0/seed2026. Treatment: identical settings with explicit process-local R16 context. Pair the same32 then128 synthetic tokens. Reuse completed matching R7 frozen-prefix controls only after source/model/input identity verification.
4. Require finite nonzero adapter gradients, adapter-only update, initial loss parity and matched gradient relativeL2≤1e-3. If the control cannot finish, do not claim matched equivalence at that length or waive the gate. Stop on failure, preserving artifacts.
5. Only after matched gates pass, probe complete3505 then8068-token training pairs using the pinned R7 selections. Refresh the max selection if R3/prompt changes it. Keep only if complete-prompt gradients/updates are valid within budget. Tiny-input speed and CPU math are not evidence of model throughput or heldout gain.
6. R5 remains a separate≤1h Mac/≤2GPUh pilot; select by train-heldout150 agent CI95 lower bound>0. R16 cannot authorize full training, change BEST or create a submission.

Evidence: `outputs/v11-r16-cpu-parity-01.json`, `outputs/v11-r16-param-parity-01.json`, and `tests/test_r11_chunked_gdn.py`. No model probe has run.

CPU applicability follow-up (R11-0075): all6FP32 but only4/6FP16 cases pass at the same1e-3 tolerance. Actual128-dimensional heads at32/96tokens have k-gradient relativeL2 0.00353666/0.00340073. Keep R16 disabled and block its model probe until this discrepancy is understood and required parity gates are satisfied. Earlier smallFP32 evidence does not establish FP16/model equivalence. Original R7 remains unchanged. Evidence: outputs/v11-r16-dtype-headshape-cpu-01.json.
