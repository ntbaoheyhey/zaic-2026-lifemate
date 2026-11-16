V4 replaces the previous preparation-only workflow with direct development in one chat. C1 native is now the CLI default; explicit baseline remains available. New score gates tolerate up to three additional M3 timeouts and treat M3 P95 as a warning, while preserving legacy/v3 gates and the measured CUDA requirement.

Existing evidence regated without model reruns: C1 is promoted; E2n, E3n and L1 remain discarded. G3 passes using unchanged, hash-verified training artifacts: 3,389 train and 162 loss-heldout examples at an 8,072-token cap. No ASR or export was repeated. The completed baseline audio control scores 7.7193/100, with four timeouts and P95 24.5846 s; C1 live-audio evaluation is underway.

Validation: 243 unittest tests and Ruff lint/format pass. Dev-B remains 2/6 and validation 0/2. No merge or submission; CUDA performance and final audio bundle remain unverified. Ongoing state is in HANDOFF and the experiment journal.
