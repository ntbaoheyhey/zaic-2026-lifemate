# Solution #1 — pipeline-03

Status: **READY FOR USER SUBMISSION — Solution #1**. CPU04 passed with exit code 0, two samples and four actual tool calls. The exact cleanup archive and checksums were reverified on 08 November 2026 at 06:34 VN. Matching GPU03 A152 passes. The user reports **29.68** for cleanup-package public634 file02, matching the reference exactly and passing the fixed public confirmation gate. Drive upload and solution portal submission remain the user's next steps; neither is claimed complete.

## Archive

| Item | Value |
|---|---|
| File | `lifemate-pipeline03-v16-cleanup.tar` |
| Size | 13,731,736,576 bytes (12.79 GiB) |
| Docker image | `lifemate:pipeline-03-v16-cleanup` |
| Image ID | `sha256:a9dc02103d34c37eafa7cf7f392c295283bc6855da04ec67a59eee480a1df82e` |
| Checksum MD5 — portal field | `eb5b48adc6dee6e68baa821c4ddecfbd` |
| SHA-256 — integrity check | `6b38178d125f6bdee6872f83d1505412685b19ca09d982c607fcfd5a468d0442` |
| Package SHA-256 | `c34f9c4dd39d77dc5781e1af783abb83fa31b0661240f790264f2b6288bd3481` |

The tar and all 27 OCI blobs were verified after export. The previous tar is
superseded; its image and checksum receipt are retained for recovery. CPU04
has passed offline with the cleanup image and the Mac model lock is released.

The package changes only the final post-output worker join from 1 to 30 seconds.
The per-sample watchdog remains 30 seconds, timeout cleanup remains 1 second,
and the CUDA entrypoint hash is unchanged. GPU/public results from the previous
package are historical controls; fresh checks must cover this package.

## Portal fields and user action

The saved official portal source identifies three fields: **Google url**,
**Checksum MD5**, and **Describe your solution**. LifeMate is the selected challenge.

1. Upload `outputs/release/pipeline-03/lifemate-pipeline03-v16-cleanup.tar` to Google Drive.
2. Grant the organisers the access required by the official submission guidance.
   Verify they can download the entire file; a local Drive path is not a URL.
3. Put the downloadable Drive URL into **Google url**.
4. Put the MD5 above into **Checksum MD5**. This field does not take SHA-256.
5. Paste the description below into **Describe your solution** and submit
   solution #1 yourself.

The agent has not uploaded the archive to Drive or submitted it on the portal.
Kaggle datasets and notebooks remain private with verified Editor access for
the **Zalo AI Challenge 2026** group; this does not share the Drive archive.

## Description — English

LifeMate pipeline-03 uses the fine-tuned Qwen3-ASR-0.6B ASR2 checkpoint 792 and
Qwen3.5-4B agent checkpoint 200 with MMR-selected demonstrations (2,048-token
budget), a native tool controller, schema validation and repeat suppression.
It runs offline with greedy decoding, FP16 for ASR and LLM, context at most
16,384 tokens, one real ToolEnv per sample and a 30-second watchdog. Outputs
contain the sample ID, actual executed tool calls and environment state hash.
The system has 5,321,691,648 model tensor parameters, including 4,539,265,536
LLM parameters. Input is mounted at /data and output is result/submission.jsonl.

## Description — Vietnamese

LifeMate pipeline-03 sử dụng Qwen3-ASR-0.6B đã tinh chỉnh, ASR2 checkpoint 792,
và Qwen3.5-4B checkpoint 200, kết hợp ví dụ được chọn bằng MMR với ngân sách
2.048 token, bộ điều khiển công cụ, kiểm tra schema và chặn lặp. Hệ thống chạy
hoàn toàn offline, giải mã greedy, dùng FP16 cho ASR và LLM, context tối đa
16.384 token, đúng một ToolEnv thật mỗi mẫu và watchdog 30 giây. Kết quả gồm
ID, các lời gọi công cụ đã thực thi và state hash. Tổng số tham số tensor là
5.321.691.648, trong đó LLM có 4.539.265.536 tham số. Dữ liệu được mount tại
/data và kết quả ghi vào result/submission.jsonl.

## Validation and limits

- CPU04 PASS: production entrypoint, container exit 0, two ordered samples,
  four actual calls matched against per-sample call journals, valid state
  hashes, zero inference errors/timeouts. Final worker cleanup took 1.448033 s.
  CPU FP32 adapters and a 7,200-second diagnostic watchdog were used; this
  proves container execution and clean exit, not GPU latency or parity.
  Production remains FP16 with a 30-second sample watchdog.
- Prior CPU03 exited 1 after producing both samples because the final worker
  join exceeded one second. The new package changes only final post-output
  cleanup to a 30-second join; failure cleanup remains one second.
- Previous-package GPU A152 PASS (not a gate for this archive): 30.557644, score CI95% [23.684054,37.678885], paired delta 0 [0,0] versus BEST; 16 empty, one timeout, zero execution errors. P50 14.722990 s, P95 27.871445 s, peak observed memory 10.856002 GiB. Exact package cd468f2d and entrypoint 53fbe434 on Kaggle T4 FP16. Kaggle does not run Docker.
- New-package GPU03 A152 PASS: score30.031328, CI95% [23.220316,37.149201]; paired delta-0.526316 CI[-1.578947,0] versus BEST,16 empty,3 timeouts,0 execution errors. P50 15.146920s, P95 28.602307s, peak10.856002GiB. The fixed S1 gate passes (absolute difference <=1 point; timeouts <=3). This validates the package, not a new BEST. Kaggle runs the exact entrypoint on T4 FP16; it does not run Docker.
- Public634 cleanup-package file02 is ready: `outputs/submissions/v16-pipeline03-package-02/submission.jsonl`; 634 ordered unique IDs, zero filled samples, 83 empty, four timeouts, zero execution errors and zero uncertain calls. Actual calls and state hashes pass the existing shard merger and submission validators. Submission SHA-256: `1fd5a9faae01eed32fa7993b6b17adf06e46f6e1b8bdbb4fd6934104f557435f`. The user reports **29.68** for this exact result file on 08 November 2026. The gap from the 29.68 reference is **0.00**, within the fixed ±1.5-point tolerance (28.18–31.18), so the public confirmation gate passes. This report was not independently read from the portal and is not a model promotion. Old-package file01 is historical and does not validate this archive.
- A30: unmeasured. FP16 is fixed; see A30-RISK.md for kernel/memory differences.

Evidence: outputs/handoff/v16/image-export-cleanup.json,
outputs/handoff/v16/cpu-production-03/receipt.json,
outputs/handoff/v16/cpu-production-04/receipt.json, outputs/handoff/v16/s1-public-confirmation.json,
outputs/kaggle/v16-s1-pipeline03-a152-03/results/a152-gate.json,
outputs/submissions/v16-pipeline03-package-02/summary.json, model-release-check.json
under outputs/handoff/v16, and the archived official rules/portal source under
outputs/l10-sources. No predicted score is claimed.

The frozen release.json inside the archive records its pre-gate build state.
The external verification.json and the receipts above record the completed S1
gates; the archive bytes have not changed. Both pinned model revisions predate
the 26 October 2026 cutoff and use Apache-2.0 (see model-release-check.json).
