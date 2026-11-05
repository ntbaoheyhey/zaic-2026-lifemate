# R31 — coverage audit and conditional experiment

The frozen 32-pair CUDA pilot exposes 25 call targets and 7 terminal targets: 21/143 tool types, 29/205 argument fields, 1,148/167,069 supervised tokens, and 32/724 original sources. R24 shows no novel R3 call target in this prefix. It can assess aggregate short adaptation, but cannot isolate STaR efficacy. Do not change its recipe, seed, budget or checkpoint boundaries.

Source: [Zelikman et al., STaR (2022)](https://arxiv.org/abs/2203.14465), which trains on retained successful rationalizations. This supports testing retained trajectories, not a particular sampling ratio or expected LifeMate gain.

Next conditional experiment, after the current pilot and full R3 curation: first design a CPU-only source-balanced inclusion plan. Compare main + R4 against main + R4 + reviewed R3 with matched original sources, token/update budget, prompt, model and seed. Keep heldout150 disjoint and select by paired agent score with CI95 lower bound > 0. Record tool and argument errors as diagnostics. No new GPU run is authorized by this proposal; do not extend the current 2 GPU-hour pilot or start full training without the exact user instruction.

Evidence: outputs/v11-r31-supervision-coverage-01.json and outputs/v11-r24-sampler-exposure-cpu-01.json. No quality gain established.
