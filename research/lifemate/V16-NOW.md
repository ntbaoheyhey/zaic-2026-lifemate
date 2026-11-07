v16.2 governs (merges v16 + v16.1)
# V16-NOW — ACTIVE 2026-11-08T01:31:08.625873+07:00
- S1 NOT READY;S3 planned:CPU04 PASS exit0,2samples/4calls;tar/hash verified;GPU03 PASS30.031328;3timeouts/0errors.
- S2-1:old-package public01 VALID634/0fills/4timeouts;user upload pending;does not confirm cleanup tar. Public02:acc4 submitted/acc6 uploading.
- L3 REJECTED28.474311;delta-2.083333 CI[-6.228070,1.929825];ASR-only152pairs COMPLETE;CER12.956→13.207%;slots17/26→16/26.
- acc1 → notebook-zaic26-v16-b1-mmr-epoch1-resume-02 → start 07Nov 22:16VN → RUNNING;next 08Nov 01:40VN.
- acc2 → notebook-zaic26-v16-b2-none-epoch1-resume-02 → start 07Nov 22:20VN → RUNNING;next 08Nov 01:47VN.
- acc3 → notebook-zaic26-v16-s2-pipeline03-public-p1-01 → start 07Nov 23:17VN → COMPLETE;file01 validated;account free.
- acc4 → notebook-zaic26-v16-s2-pipeline03-public-p0-02 → start 08Nov 01:13VN → RUNNING;next 08Nov 01:33VN.
- acc6 → notebook-zaic26-v16-s2-pipeline03-public-p1-02 → start 08Nov 01:12VN → CLAIMED;upload PID70714/session25535;dependent push PID76469/session65032.
- acc8 → notebook-zaic26-v16-s2-pipeline03-public-p0-01 → start 07Nov 23:16VN → COMPLETE;file01 validated;account free.
- acc5 external/acc7 T053 untouched;Mac model lock released;no model running;disk235GiB.
- L2 CLOSED:H15043.731698;delta0 CI[0,0];audio replay0/282 changes;no exact-config A152.
- L1 verifier/epoch2 builder ready;T100>50.24 required. B3 CPU exclusion632/634,0matches;still incomplete/gated.
- Next1:adopt acc6 upload25535 and dependent push65032;do not duplicate. Collect finish-upload.json and sharing receipts.
- Next2:collect public02 after terminal status;old file01 is historical package only;S1 requires cleanup-package public score.
- Next3:collect B1/B2 at recorded checks;verify_v16_training.py covers resumed histories;strict T100>50.24 before epoch2.
- Schedule/user-selected chat rebound23:53:exactly1 v16.2 hourly ACTIVE;12older PAUSED.
- Blockers:cleanup-package public result/score pending;A30 unmeasured,FP16 forced.
