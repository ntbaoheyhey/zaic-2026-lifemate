v18.1 cleanup checkpoint read 2026-11-09 14:29 VN.
BEST remains C1+C19 at public29.81000 and A15233.847118.
W1 public shard0 on acc4 reports ERROR at14:26 VN and its outputs need collection.
W1 shard1 preserved a050/a070/a085 before soup preparation failed.
S1 main200 on acc7 and soup on acc3 remain RUNNING at14:26 VN.
S1 base/a050 on acc8 and a070/a085 on acc6 remain RUNNING at14:26 VN.
S1 T1 checkpoints30/44 on acc5 reports ERROR at14:26 VN and needs diagnosis before retry.
T1 adapters30/44 and all retained ASR3 checkpoints remain protected on Mac.
E1 and D1 failed S2, ASR3 failed its acoustic screen, and B1/B2 remain closed.
Cleanup removed22 obsolete files and reclaimed7.954GiB with hashes and recovery instructions recorded.
Mac S1 stays stopped with restart disabled and current free disk is157.3GiB.
Next collect both failed runs for diagnosis and complete the four running CUDA S1 panels before new inference or training.
