# R7 — MLX backward feasibility (queued after R1/R3)

Measured failure: both historical BF16/4-bit LoRA16 smoke jobs failed at gradient materialization with `metal::malloc Resource limit (499000) exceeded` (R11-0015).

Question: does enabling training-mode sequential GDN in frozen layers create unnecessary graph resources? Apple source uses `use_kernel=not self.training`; the ops path loops over every token. MLX docs say extremely large lazy graphs can be costly. This is a hypothesis, not a proven cause.

- Control: main MLX4-bit, rank4/dropout0 LoRA, same input/seed, blanket train mode; begin with a tiny32/128-token synthetic feasibility input, not a quality evaluation.
- Treatment: only completely frozen prefix layers use eval/kernel mode, trainable suffix stays in train mode. Compare logits/loss at initialization and gradients where both complete; relative tolerance1e-3. Never use a kernel without a derivative on a trainable recurrent layer.
- If still infeasible at a representative whole training prompt, separately probe LoRA on last full-attention layer only; this changes adapter capacity, so it cannot serve as the matched remedy for LoRA16.
- Keep only if gradients are finite/nonzero, update changes adapter only, initial parity passes, and a real whole prompt completes under Mac budget. No quality claim from loss. No truncated prompt enters SFT data.
- Pilot still requires R3 yield decision and frozen R1/P prompt; select by heldout150 agent CI95 lower bound>0. No full training without exact user command.

Sources: Apple/ml-explore (2025 source, accessed2026), [qwen3_next.py](https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/models/qwen3_next.py), [gated_delta.py](https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/models/gated_delta.py), [lazy evaluation](https://github.com/ml-explore/mlx/blob/main/docs/src/usage/lazy_evaluation.rst). Snapshots and SHA256: `outputs/v11-r5-mlx-research-01/manifest.json`.

CPU length audit: current main/R4 pair medians are6325.5/6389tokens and maxima8068/8067. The2743-token selection is only the easiest complete nonterminal pair. Launch-plan02 requires an additional complete8068-token pair after the feasible capacity passes2743; otherwise do not launch the current mixed pilot. Selection/report/data/source hashes and complete token masks are checked. Refresh the stress selection if the retained inference prompt or data changes.

Matched gradients are verified with `scripts/r11_probe_parity.py` after each completed control/treatment pair. It checks hashes, exact source/input/layer identity, finite nonzero gradients, adapter-only update gates, and relative L2/loss tolerance1e-3. Failed or incomplete arms cannot advance the ladder. CPU synthetic rejection/roundoff tests and720fulltests pass;this is not a main-model probe.

Before the first real probe, the runner now verifies the converted model/tokenizer fingerprints and records seed, exact LoRA configuration, installed runtime versions and token-input hash. Matched parity refuses absent or changed identities. The strengthened source invalidates launch-plan03; refresh the plan after final R3 data checks before launching.741fulltests/Ruff531PASS; no real model probe yet.

Reduced-capacity fallback preparation (R11-0118): CPU topology audit confirms final block31 is full attention, all31 preceding blocks stay frozen/eval, and only14 adapter tensors in block31 are trainable. A reduced-dimension quantized final block has identical train/eval outputs and adapter gradients. This is a separate one-block capacity, not a matched remedy for the failed LoRA16 gradient gate. Its frozen plan is `outputs/v11-r7-lastlayer-launch-plan-01.json`: tiny32 against stock all-eval initial loss (relative<=1e-3), finite nonzero gradients and adapter-only update, then separately inspected128 and complete2743/8068-token probes. No automatic follow-on or pilot is authorized by the CPU result. All LoRA16 results and failed gates remain unchanged.
