# Conditional I13 full-data attempt

Do not prepare, upload or launch until the existing I13 run is collected and its original gate passes. A low training loss alone is insufficient. Collect lightweight files only, then run `scripts/v208_score_lr.py` with the original plan and fixed H50. The dedicated training-log reader fixes the id/source schema mismatch without rerunning a model.

After a real PASS, `scripts/v208_lr_full.py` verifies the saved report against exact source order, collection hashes, paired baseline losses and H50 metric. It prepares one fresh complete G1 attempt at LR 5e-5, preserving 3,267 sources, 30% masking, the 9,801-update schedule, single GPU, 12-hour cap, ASR2 and I10. Training stops after epoch one for the unchanged H150/A152 decision. It does not establish launch readiness or a G1/public pass.

The existing I13 optimizer marks its 1,600-source subset as a complete epoch. Reusing the old epoch continuation unchanged would skip 1,667 first-epoch sources; use the complete original manifest from the same base. The measured old full epoch took 21,475 seconds (5.965 hours), leaving room in a fresh 12-hour attempt for the existing three-hour evaluation reserve and setup. Recheck actual pilot throughput before launch.

After preparation, run the sealed-source bootstrap, select an idle CUDA-verified account with sufficient live quota, read each private source, claim under the shared lock, and verify private/group Editor access after the push. No public/private test input enters training. No extra GPU work is authorized by fixture results.
