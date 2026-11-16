# c720 final submission — preparation draft, NOT uploadable yet

Candidate: G1d retained c720, alpha1, F5 initializer; frozen W-PL all5036 epoch4 ASR; controller453ae9f1 recovery+date, cap3, untranslated fallback false. Qualified source f616445c4b17ac671406813d2f2d62c985e3b3f4.

User-reported exact-stack public score:58.33, file outputs/public/v27.9-mon/15-g1d-c720.jsonl, SHA256599446b34353a7a5a9941e9ddd232b9e497baad6d548b01a33637f4c50c6718a. This is not a private-score prediction.

Current stage: all five primary jobs completed and raw checked; v28 parity accepted632exact+2verified hard-timeout prefixes, notebook317/317, P30zero unexplained. User explicitly chose c720 after timing4timeouts@50/66T4slow. Three rescue attempts were skipped after the11:30deadline during the user-requested pause. c720 sealed context is now prepared; image/archive/C4 still pending. Do not upload this draft.

## Known risk

The runtime allows the initial worker startup plus3 restarts. A fourth worker loss can leave subsequent samples with model_unavailable fallback outputs. This is possible in production; absence in observed runs does not prove it cannot happen on private inputs.

W2 examined all6 retained S2/S3 30-second runs (1902 sample executions):0 hard kills,0 worker restarts,0 model_unavailable; maximum observed sample time27.360979416seconds. The maximum restart count in any run was0/3, so none approached exhaustion. Four S3 runs include diagnostic and selected attempts; these are repeated executions of the same public panels, not1902 unique examples. c720 P30 is now independently checked:634executions,0hard kills,0worker restarts,0model_unavailable. Across all8P30runs,2536executions showed0hard kills/restarts. This still does not prove zero risk on future private inputs.

Actual source policy uses a27-second soft admission deadline and28.5-second work cutoff, retaining1.5seconds for cleanup inside the30-second watchdog. The v28 overview's27.5seconds is the reporting threshold, not the configured soft deadline. Keep source unchanged to preserve qualification evidence. Evidence: work/v27/w2-restart-risk-v28.json and outputs/handoff/v22/C/v27C-w2-restart-risk-v28.json.

## Final fields — fill only from C4-checked evidence

Archive path/bytes/MD5/SHA256: PENDING.
P50:632/634exact+2strict hard-timeout prefixes under v28W1.2; both prefix states independently reexecuted. P30:575exact+59deadline prefixes/0unexplained, all59prefix states reexecuted. Notebook:317/317exact against CLI. P50timing:4timeouts@50/66T4samples>27.5seconds; numeric gate fails but user explicitly approved c720 under W1.6. Source/runtime/controller bytes unchanged.
K1/K2/K3 producer+checker/K4/K5/K5b/C4: PENDING.
Image ID, sealed release, K3 times and same-MD5 binding: PENDING.

## Measurement limits

No RTX5090 execution or timing was measured. Kaggle timing is T4; CPU emulation smoke is functional evidence with an extended diagnostic watchdog, not30-second performance. Production30-second output has no separate public score. Private ranking is unknown.

## User action after C4 GO

Upload the final tar to Google Drive with Anyone with the link, then submit the link and MD5 on the portal. Use today's one Docker solution test only on this final image. The user performs upload and submission.

Portal upload/test/result: not yet reported. Deadline16November2026 23:59Asia/Ho_Chi_Minh.
