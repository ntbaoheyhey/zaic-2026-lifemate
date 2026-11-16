# R15 — upstream chunked GDN correctness screen

Measured trigger: earlier main LoRA first-backward probes failed with Metal resource limit499000. R7 tests frozen-prefix mode first. While P owns Mac, R inspected upstream proposals without installing them or changing R3.

Primary sources, accessed2026-11-05:
- [MLX-LM issue1956](https://github.com/ml-explore/mlx-lm/issues/1956), timothyzhbw-jpg,2026: “step time grow roughly in proportion to how many GDN layers”. Independent comments support investigating the per-token backward path; those measurements are not LifeMate measurements.
- [MLX issue4464 maintainer comment](https://github.com/ml-explore/mlx/issues/4464#issuecomment-5595997328), zcbenz,2026, discusses repeated compilation with different shapes. This differs from a first-backward failure and does not establish our root cause.
- [PR1870](https://github.com/ml-explore/mlx-lm/pull/1870), adityak74,2026, open, head `3b04b9f1992fb83c4210228f7eb1c9dc72827e49`: block-recursive triangular inverse, bounded decay ratios.
- [Draft PR2021](https://github.com/ml-explore/mlx-lm/pull/2021), kru2710shna,2026, head `a06ca01eb1f33aa6a93a151369684bc7927008c0`: Newton-Schulz inverse. Both proposals target scalar gates without a mask and claim differentiable chunkwise recurrence.

Frozen CPU experiment: installed sequential `gated_delta_ops` is the control. Extract only the reviewed pure array functions from pinned sources in a separate CPU process. Use the proposals' default chunk64, normalized keys, same seed2026, fp32, and relativeL2≤1e-3 for output, state and every gradient. No data/model loading or package changes. This is a mathematical/runtime screen, not model quality or speed evidence.

Results:
- Nine cases with q/k/v/g/beta/state leaves: PR1870 passes7/9, failing extreme decay and zero-g derivative; PR2021 passes6/9, with nonfinite gradients at strong/extreme/zero gates.
- Follow-up uses the installed `compute_g` and sigmoid, differentiating all eight actual inputs q/k/v/a/b/A_log/dt_bias/state. Each proposal passes2/5. PR1870 remains finite but exceeds tolerance at strong/extreme/underflow cases (max relative errors0.00136,1.885,0.0481); PR2021 gives nonfinite gradients. The original failed screen remains unchanged.
- Reject both unmodified proposals for Mac model probes at present. Do not relax tolerance or change production runtime. A future corrected implementation needs the same CPU cases before any separately bounded, matched model probe.

Artifacts: `outputs/v11-r15-mlx-sources-01/`, `outputs/v11-r15-cpu-parity-01.json`, `outputs/v11-r15-param-parity-01.json`. Source snapshots and hashes are retained locally. R3part2 remains queued after Pquota; R7 remains governed by launch-plan02.
