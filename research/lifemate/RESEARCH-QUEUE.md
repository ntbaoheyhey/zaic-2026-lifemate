# v19.2 research queue

U2 | U | >=10 | CPU | ACTIVE | Derive train-gold clarification rule; execute 50 invented typed tasks; hash-audit 20, pass >=18.
U3 | U | >=10 | CPU then <=0.5 GPU-h | OPEN | Freeze 120 held-out tasks; establish feasible calibration for a100 < a050 < a035 before use as R1.
U1 | U | >=10 | CPU then bounded teacher only if needed | OPEN | Apply corrected read/ask verifier to existing44; hash-audit20; require precision>=18/20,yield>=60%,11apps.
B1 | B | >=10 | CPU | OPEN | Re-execute train-only entity/value swaps and consistent schema renaming; preserve complete trajectories and holdouts.
B3 | B | >=10 | CPU | OPEN | Add explicit ask-versus-act pairs based on known versus retrieval-dependent missing values to U2.
B5 | B | >=10 | CPU | OPEN | Add complete multi-step typed U2 goals; inspect missing last-write and terminal-ask coverage.
E2 | U | enables>=10 | CPU/source reading | ACTIVE | Record exact official rules and scope of the user's catalog/code authorization; never consume public examples.
E1 | U | >=10 | source reading | OPEN | Compare APIGen/ToolACE/Hammer data sizes; set diversity target rather than copy benchmark claims.
B2 | B | >=10 | source reading then cost estimate | OPEN | Estimate verified rejection-sampling cost after U2/U11 are frozen.
B4 | B | >=10 | depends on B2 | BLOCKED | No preference pilot before verified paired rollouts exist.
A1 | A | 5-10 | source reading/CPU | OPEN | Estimate n-best ASR and number/date normalization after higher-ceiling data work.
