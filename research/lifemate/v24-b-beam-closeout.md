# v24-B beam pilot close-out

The held-out W-PL epoch-four beam pilot is closed with verdict **fail** because
the registered one-physical-GPU-hour budget ended before both arms covered all
534 development clips. This is a feasibility failure, not a full-panel quality
verdict. No public beam file or ASR adoption is authorized by this result.

The unchanged sample-batched decoder used greedy decoding and then beam five,
with seed 2026 and one visible T4. Greedy completed 534 clips from 152 sources.
Beam completed 306 clips from 115 sources before the explicit wall deadline.
The retained exception is `TimeoutError: Beam pilot budget exhausted`; no CUDA
out-of-memory error appears in the retained log. Allocation used 0.489445 quota
GPU hours, or 0.978890 physical hours for the two allocated T4s, within the cap.

| Measurement | Greedy, full panel | Greedy, common partial panel | Beam five, common partial panel |
|---|---:|---:|---:|
| Clips | 534 | 306 | 306 |
| CER | 5.51097% | 5.27914% | 5.37025% |
| Broken literal arguments / eligible | 5 / 66 | 3 / 55 | 4 / 55 |
| Empty transcripts | 0 | 0 | 0 |
| Measured T4 decode seconds / clip | 1.13600 | 1.45766 | 2.87379 |

The partial columns cover exactly the same completed clips and use C's unchanged
argument-level scoring code. They are diagnostic only and cannot satisfy the
registered 534-clip quality criterion. End-to-end public sample latency was not
measured; no claim about the fourteen-sample 30-second threshold is made.

No retry or extra beam GPU allocation is planned. The independent low-learning-rate
continuation remains active. The selected W-PL all-clips epoch-four ASR is unchanged.

Evidence: `outputs/handoff/v22/v24b-wpl-beam534-01-result.json` and
`outputs/kaggle/v24b-wpl-beam534-01/collected/collection.json`. These local receipts
bind the source, model, transcript files, scorer and measured allocation. Raw
transcripts and sample identifiers remain outside Git and the release image.
