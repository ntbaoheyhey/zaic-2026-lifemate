v16.2 governs (merges v16 + v16.1)
# V16-NOW — ACTIVE 2026-11-08T00:36:24.369597+07:00
- S1 NOT READY;S3 planned:CPU04 PASS exit0,2samples/4calls;tar/hash verified;GPU03 RUNNING00:30.
- S2-1:old-package public634 onacc8/acc3 RUNNING at latest checks;new-package confirmation pending.
- L3 REJECTED28.474311;delta-2.083333 CI[-6.228070,1.929825];ASR-only152pairs COMPLETE;CER12.956→13.207%;slots17/26→16/26.
- acc1 → notebook-zaic26-v16-b1-mmr-epoch1-resume-02 → start 07Nov 22:16VN → RUNNING;next 08Nov 00:39VN.
- acc2 → notebook-zaic26-v16-b2-none-epoch1-resume-02 → start 07Nov 22:20VN → RUNNING;next 08Nov 00:47VN.
- acc3 → notebook-zaic26-v16-s2-pipeline03-public-p1-01 → start 07Nov 23:17VN → RUNNING;next 08Nov 00:39VN.
- acc4 → notebook-zaic26-v16-l3-asr-only-a152-01 → start 07Nov 23:20VN → COMPLETE;scored00:31VN;acc4 free for gated public02.
- acc6 → notebook-zaic26-v16-s1-pipeline03-a152-03 → start 07Nov 23:47VN → RUNNING;next 08Nov 00:50VN.
- acc8 → notebook-zaic26-v16-s2-pipeline03-public-p0-01 → start 07Nov 23:16VN → RUNNING;next 08Nov 00:39VN.
- acc5 external/acc7 T053 untouched;Mac model lock released;no model running;disk235GiB.
- L2 CLOSED:H15043.731698;delta0 CI[0,0];audio replay0/282 changes;no exact-config A152.
- L1 resumed-report verification and epoch2 builder ready;B1/B2 require epoch1 completion and strict T100>50.24.
- Next1:collect GPU03 at next check;CPU04 exit0 and archive/hash gates passed.
- Next2:collect existing public shards and launch public02 on free accounts only after GPU03 PASS.
- Next3:launch prepared public02 after GPU03 pass;finalize_public.py and score_asr_only.py ready for terminal outputs.
- Schedule/user-selected chat rebound23:53:exactly1 v16.2 hourly ACTIVE;12older PAUSED.
- Blockers:new-package GPU/public;A30 unmeasured,FP16 forced.
