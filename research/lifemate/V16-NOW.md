v16.2 governs (merges v16 + v16.1)
# V16-NOW — ACTIVE 2026-11-08T00:06:59.382324+07:00
- S1 NOT READY:CPU03 exit1;cleanup image rebuilt;CPU04 1/2samples00:08;GPU03 submitted23:47.
- S2-1:old-package public634 onacc8/acc3 RUNNING at latest checks;new-package confirmation pending.
- L3 REJECTED28.474311;delta-2.083333 CI[-6.228070,1.929825];ASR-only diagnostic RUNNING.
- acc1 → notebook-zaic26-v16-b1-mmr-epoch1-resume-02 → submitted 22:16:44VN → RUNNING;next 00:18:57VN.
- acc2 → notebook-zaic26-v16-b2-none-epoch1-resume-02 → submitted 22:20:07VN → RUNNING;next 00:26:50VN.
- acc3 → notebook-zaic26-v16-s2-pipeline03-public-p1-01 → submitted 23:17:21VN → RUNNING;next 00:18:54VN.
- acc4 → notebook-zaic26-v16-l3-asr-only-a152-01 → submitted 23:20:02VN → RUNNING;next 00:26:54VN.
- acc6 → notebook-zaic26-v16-s1-pipeline03-a152-03 → submitted 23:47:40VN → SUBMITTED;next 00:07:40VN.
- acc8 → notebook-zaic26-v16-s2-pipeline03-public-p0-01 → submitted 23:16:49VN → RUNNING;next 00:18:12VN.
- acc5 external/acc7 T053 untouched;Mac lock CPU04;one model container running;disk233GiB.
- L2 CLOSED:H15043.731698;delta0 CI[0,0];audio replay0/282 changes;no exact-config A152.
- L1 epoch2 builder ready;B1/B2 require epoch1 completion and strict T100>50.24.
- Next1:collect CPU04 exit/schema/actual-call receipts;cleanup tar exported,all27blobs and SHA256/MD5 verified.
- Next2:collect GPU03 A152 and existing public/ASR-only jobs at recorded next checks.
- Next3:launch prepared public02 after GPU03 pass;finalize_public.py and score_asr_only.py ready for terminal outputs.
- Schedule/user-selected chat rebound23:53:exactly1 v16.2 hourly ACTIVE;12older PAUSED.
- Blockers:S1 clean exit,new-package GPU/public;A30 unmeasured,FP16 forced.
