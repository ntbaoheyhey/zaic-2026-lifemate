# F4 inference-weight intake for S2-pre

On 15 November 2026, the fixed F4-c6188 alpha1 export completed and its sole
collector exited successfully. Completion was observed within 23 minutes of the
first terminal-status observation. The job was not relaunched.

The verified export contains 16 inference model files, 11,924,776,957 bytes
(11.105814 GiB). Conservative tensor-element counts are 4,411,424,256 for the
LLM and 1,543,304,960 for frozen W-PL all5036 epoch4: 5,954,729,216 total.
The collector checked SHA256, file sizes, F16 headers, counts and the merge
receipt. The follow-up audit checked all 474 source pins, the model manifest,
file sizes, frozen ASR identity, collector/claim closure and protected S1 files.
No duplicate downloaded model tree remains. Free space was 146.139 GiB.

The unsealed export manifest is
`acc50b85529feff6f6eb59546c400f058b15b44555e73ee949cf2d4917fd97c0`.
Its source remains `2eba07d51ea6ad5e8528e99ea52b01b37bf7e0ba`, the inherited
export source. It is not D's frozen final controller. The original c6188
checkpoint, resume and collection receipts bind to the selected adapter and
this merge's base/adapter/spec identity.

Evidence is retained in `outputs/release/v26-s2-pre/f4-weights-intake.json`,
`outputs/kaggle/v26b-f4-merge-01/collected/collection.json` and
`outputs/handoff/v22/v26B-f4-reproduction-binding.json`. Inference weights are
in `outputs/release/v26-s2-pre/weights-export-context`.

B's config-driven weight-reuse preparation at `3196fa65` passed 35 targeted
tests, the full 2,163-test suite with 48 skips, and Ruff on source, scripts and
tests. These checks cover the prepared B code, not the eventual D-integrated
source. All B claims are terminal-collected; no B collector remains active.

B20 remains unfinished. A/C have a concrete request for a new exact F4
reproduction descriptor, including original training-chain sources and this
executed merge, before the 20:30 preparation handoff. The completed F5/S1 dossier
stays protected. D's actual freeze/default config, combined-source validation,
both GPU proofs, P30 timing, notebook equality, S2 image qualification and C GO
remain pending. No S2 performance, seal, final selection or RTX5090 timing is
claimed. S1 and its DONE files are unchanged.
