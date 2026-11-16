# Exact selected LLM chain

The descriptor includes original I13 and all five C2 stage snapshots, retained training receipts and parent adapter bindings. Their existing source-origin and input-membership checks are independently hash-verified in receipts/common-ancestry-reverification.json and receipts/inherited/.

| F4 stage | Selected checkpoint | Sources seen | Completed / attempted updates | Skips | Epoch / cursor | Cumulative training seconds |
|---|---|---:|---|---:|---|---:|
| v22a-f4-fri-seg01 | c00003216 | 3216 | 801 / 804 | 3 | 0 / 3216 | 38932.092742571 |
| v22a-f4-seg02-r02 | c00006188 | 6188 | 1544 / 1547 | 3 | 1 / 2044 | 77866.80216312999 |

The first job ended remotely ERROR while retaining its valid selected segment checkpoint. The intervening v22a-f4-seg02 attempt failed on an unavailable resumed_state import before any training/checkpoint output; it is not a trained ancestor. The retry used the exact c00003216 transfer. Its resume SHA256 is 4a8f2e1d6863d2a4005c29e0d6dbc4408809a5821c5a23daff5d1e1ef80241e9 and the shared training fingerprint is e88f98d3ab63e877ab401509fe23e714b7713d646757275378bb2f3813a04b92. Optimizer and RNG state are hash-bound by the retained resume receipt; C did not load them.

The continuation adds 2972 sources. The actual planned update count changed from 2072 to 3108; retain this scheduler change when reproducing the original runs. Both stages use learning rate 2.5e-5, gradient accumulation 4, warmup ratio 0.03 and seed 2026. Their nominal epoch has 1899 GOLD, 1545 NOISY, 450 invented program replay and 250 masked replay rows (4144 total). Nominal counts are not measured realised shares for the selected partial second epoch.

The selected final receipt SHA256 is e3802522fd441856392e90767d650b452fdaa7337df7ebb3b95d50d0a561fe27; the final resume SHA256 is 1e47d69d09a998673bf3f9f68ff8324b8c50cb547e956df2ffe1c2d51921af38. The selected adapter weight SHA256 is ac5154b1dd4355e95606e4525019235a06af068519a2fe1a949c0553e70c3296. epoch_end=false and final_all_data=true are both true of the recorded selection; do not describe c6188 as an epoch-end checkpoint.

The continuation plan SHA256 is 964ddfb1e76a8837e0640e0cbe5b5052a8c59df5584df2cdd2f2a56e24e12182. The original continuation notebook was reconstructed by changing only three hash literals in the retained bootstrap. Its complete SHA256 matches the original launch receipt: 08584a96713ec2a3900a928da8d1a697a72773a503d2c03fc26d2c9e0097941f. The included source closure and all 1326 initial / 1325 continuation expanded input pins were matched in memory to the original executed input provenance; datasets were not copied here.

The executed v26b-f4-merge-01 uses alpha 1 and the pinned FP16 Qwen base, with the recorded untied merge preserving the input embeddings. Historical MLX model identifiers are configuration metadata, not the GPU training base. The bootstrap, child argv, package pins and dynamic wall-budget algorithm are recorded; numeric elapsed-time-dependent child budgets were not separately logged and are not invented here. This dossier describes retained runs; no fresh deterministic reproduction has been demonstrated.
