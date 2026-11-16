# v15 BOARD

| id | question (source / internal measurement) | status | account / slug | key numbers | decision |
|---|---|---|---|---|---|
| A0 | BEST controls (v14 S0, BEST; V15-A0-REUSE) | running; A152 exact reuse complete | acc6 / notebook-zaic26-v15-a0-gold-controls-01 | A152 30.557644; CI95 [23.6841,37.6789]; empty16, timeout2 | T100/H150 pending; private group Editor verified |
| A1 | All-step parity and target coverage (T001/T007; V15-A1-PARITY, V15-A1-COVERAGE) | parity and loss audit complete | CPU | 363/363 exact; 7 unreachable post-ask targets; historical E5 dropped924/3196 gold pairs | restore931 eligible train IDs, protect H150; no causal claim for rollout failure yet |
| A2 | Teacher-forced accuracy (T001/T007) | complete | Mac / a2-mac-01 | exact E5 65.29%,MMR62.81%;tool-only57.14%/55.10%;zero timeout | low action fit despite correct history; exposure bias unproven |
| B1 | Complete eligible assistant-step SFT (V15-A1-COVERAGE/LOSS; RT1-01,02,08,13) | submitted; T4 preflight then epoch1 | acc1 / notebook-zaic26-v15-b1-mmr-epoch1-01 |931 sources;2850 pairs;max11445;zero over16k | private group Editor verified; T100>50.24 required before epoch2 |
| B2 | Remove demos consistently (RT1-02 AppendixG; measured MMR baseline) | submitted; T4 preflight then epoch1 | acc2 / notebook-zaic26-v15-b2-none-epoch1-01 |931 sources;2850 pairs;max9602;zero over16k | private group Editor verified; paired B1 except demos |
