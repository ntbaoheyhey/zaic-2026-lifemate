P2/P3 A152alpha1:R1@208=38.001775,C2@240=36.999269,0errors;both PUBLIC eligible,S2pending.
RUNNING acc16:v21-r1-selected-a070-a152-01,acc17:v21-c2-selected-a070-a152-01,acc11:v21-c3-selected-a070-a152-01,acc12:v21-r1-public-p0-01,acc15:v21-r1-public-p1-01,acc10:v21-c3-probe-recovery-01,acc14:v21-r1-probe-recovery-01
P0 I22 public634 complete but S2FAIL:24empty/160>16limit;3timeouts/2schema/0errors;no public handoff or rerun.
P1 DONE:I22 alpha0.5=28.143275/alpha0.7=34.251775;I15 alpha0.7=31.100146;none>=34.4;I22 alpha1 public S2FAIL.
P2 C1closed;C2at480 probe transfer active;C3at720 recovery acc10 running,full optimizer transfer retained;C3@240 A15222.171053.
P3 R1at448 untouched H20+ASR20 recovery acc14 RUNNING;private8-file transfer verified;optimizer-only transfer active;R1@208 publicacc12/15 running.
P5 CUDA20 COMPLETE:20/20exact I22 predictions,1timeout/0errors;Docker+CPU3 structural checks retained;await promoted model for final seal.
Next:collect due alpha0.7 A152acc16/17 at17:27VN then launch C2 public;complete C2 transfer and launch recoveryacc9;check C3probe17:34/R1probe17:40.
Waiting user: none; public files require user portal upload after validation.
BEST a035 public32.65/A15235.093463 unchanged;disk93GiB;runtime image retained;no local checkpoint downloads.
On track with section5? no:14:30 public deadline missed;I22 S2FAIL closes handoff;P3 data and P5 CPU checks done;P2 continues.
Updated 2026-11-12T17:26:37.277180+07:00
