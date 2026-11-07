v16.2 governs (merges v16 + v16.1)
# V16-NOW — ACTIVE 2026-11-07T23:28:01.940987+07:00
- S1 NOT READY:CPU03 exit1;final-cleanup fix c34f9c4d building;CPU04/new GPU gate required.
- S2-1:old-package public634 2x317 running;retain results;new package confirmation required.
- L3 REJECTED28.474311;delta-2.083333 CI[-6.228070,1.929825];ASR-only running.
- acc1 → notebook-zaic26-v16-b1-mmr-epoch1-resume-02 → started 22:16:44VN → next 23:37:31VN.
- acc2 → notebook-zaic26-v16-b2-none-epoch1-resume-02 → started 22:20:07VN → next 23:41:20VN.
- acc6 → notebook-zaic26-v16-l2-visible-grounding-h150-02 → started 22:33:51VN → next 23:34:19VN.
- acc8 → notebook-zaic26-v16-s2-pipeline03-public-p0-01 → started 23:16:49VN → next 23:36:49VN.
- acc3 → notebook-zaic26-v16-s2-pipeline03-public-p1-01 → started 23:17:21VN → next 23:37:21VN.
- acc4 → notebook-zaic26-v16-l3-asr-only-a152-01 → started 23:20:02VN → next 23:40:02VN.
- acc5 external/acc7 T053 untouched;Mac lock released afterCPU03 terminal;disk251GiB.
- L2 frozen0/282audio changes;finish H150;no exact-config A152.
- L1 builder merged8c37ea9;B1/B2 epoch2 four layouts PASS;strict T100>50.24.
- Next1:finish cleanup tests/build;start CPU04 with production entrypoint.
- Next2:launch prepared S1 GPU03 on first free eligible account;collect due jobs.
- Next3:collect public+ASR diagnostics;prepare B3 CPU leakage audit.
- Exactly1 current-chat v16.2 hourly ACTIVE;12older PAUSED verified.
- Blockers:S1 clean exit,new-package GPU/public;A30 unmeasured,FP16 forced.
