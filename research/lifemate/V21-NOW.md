P2/P3 A152alpha1:R1@208=38.001775,C2@240=36.999269,0errors;both PUBLIC eligible,S2pending.
RUNNING acc9:v21-c2-seg02-r02,acc14:v21-r1-seg02,acc16:v21-r1-selected-a070-a152-01,acc17:v21-c2-selected-a070-a152-01,acc7:v21-c3-selected-a152-01,acc11:v21-c3-selected-a070-a152-01,acc12:v21-r1-public-p0-01,acc15:v21-r1-public-p1-01
P0 I22 public634 complete but S2FAIL:24empty/160>16limit;3timeouts/2schema/0errors;no public handoff or rerun.
P1 DONE:I22 alpha0.5=28.143275/alpha0.7=34.251775;I15 alpha0.7=31.100146;none>=34.4;I22 alpha1 public S2FAIL.
P2 C1 closed;C3at720 probe import error;acc10 recovery01 prepared,checkpoint transfer pending;C2seg02r02 running.
P3 R1seg02acc14 running from208;retained R1@208 A15238.001775/0errors;publicp0/p1 uploads activeacc12/15.
P5 CUDA20 COMPLETE:20/20exact I22 predictions,1timeout/0errors;Docker+CPU3 structural checks retained;await promoted model for final seal.
Next:finish R1public launches and C3 recovery transfer;at17:11 collect C2/R1 training+alpha0.7;C2public waitsacc16/17;expected outputs/kaggle/*/collected.
Waiting user: none; public files require user portal upload after validation.
BEST a035 public32.65/A15235.093463 unchanged;disk97GiB;runtime image retained;no local checkpoint downloads.
On track with section5? no:14:30 public deadline missed;I22 S2FAIL closes handoff;P3 data and P5 CPU checks done;P2 continues.
Updated 2026-11-12T17:07:25.786193+07:00
