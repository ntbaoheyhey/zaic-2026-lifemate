# ASR memory repair validation

The generic inference repair clears unused allocations before ASR, retries an ASR batch by splitting it only after a CUDA allocation failure, and moves acoustic weights to CPU before LLM inference. Successful batches keep the same decoder, order, language settings, and sample deadline.

The retained 195-sample GPU comparison produced five CUDA OOMs in the original path and no errors or timeouts with the repair. All three previously failing inputs completed with the repair. Transcript bytes matched all 192 previously successful retained samples, including the original 20-sample parity panel. They also matched all 190 samples that completed successfully in the concurrent original-path run.

The preregistered diagnostic verdict remains **fail**: only one of the three historical error locations failed again, and four of the 20 original-path parity cases failed before producing transcripts. The resulting 16/20 paired count is not a transcript regression; all 20 repaired outputs match their retained successful transcripts. Allocation failures moved between inputs. This limitation is preserved rather than relabeling the original pilot as passed.

The repair is accepted against the requested recovery and transcript-parity checks, supported by the reproduced OOMs and complete unchanged successful outputs. This is an inference bug fix, not ASR checkpoint promotion or evidence of public-score improvement. No fourth diagnostic attempt is needed for this decision.

There is a latency cost on this panel: T4 p50 rises from 10.83 to 12.46 seconds, p95 from 22.39 to 25.33 seconds, and mean ASR time from 2.24 to 4.14 seconds. The repaired maximum is 38.72 seconds, with three samples over the official 30-second limit and none over the 50-second measurement watchdog. The original timings include failed samples, so these are descriptive comparisons, not matched speed estimates. Actual A30 latency remains unmeasured.

Validation: 12 targeted CPU tests and Ruff pass. GPU evidence is retained in the shared handoff receipts; no test audio, transcripts, or predictions are included in Git. The selected ASR checkpoint is unchanged. Future public runs use the repair and retain total sample timing.
