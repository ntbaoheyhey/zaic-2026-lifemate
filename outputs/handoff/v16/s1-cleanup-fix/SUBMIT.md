# Solution #1 — pipeline-03

Status: **NOT READY TO SUBMIT**. CPU inference and archive integrity are verified.
The exact-package GPU A152 check and public634 confirmation are still pending.
Do not consume either of the two solution submissions until these checks pass.

## Archive

| Item | Value |
|---|---|
| File | `lifemate-pipeline03-v16.tar` |
| Size | 13,731,736,576 bytes (12.79 GiB) |
| Docker image | `lifemate:pipeline-03-v16` |
| Image ID | `sha256:989aa7e5fa9744a81732499ddafb37a4d188f1a5200e83d480b07e7ad9a01da7` |
| Checksum MD5 — portal field | `1f646e1ca1f6d288176a5e98d13625fb` |
| SHA-256 — integrity check | `45e01b17296c171f9a67419bc8b6545bd390d435762a69bb7a877195b6cf5d03` |
| Package SHA-256 | `cd468f2d9e1e59b46e8703ff860c1fe33a58b03cf7f654dc67a5bd52cf533200` |

The tar and every OCI blob were verified after export. The obsolete pre-mount
tar was deleted only after the new archive was verified. Docker is stopped.

## Portal fields and user action

The saved official portal source identifies three fields: **Google url**,
**Checksum MD5**, and **Describe your solution**. LifeMate is the selected challenge.

1. After the ready status is recorded, upload this exact tar to Google Drive.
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

- CPU container: two samples, four actual calls, valid output/schema/state
  hashes, zero inference errors/timeouts. FP32 CPU adapters and a 7,200-second
  diagnostic watchdog were used. Cleanup exceeded the diagnostic one-second
  join after SIGKILL, so the process exited 1; this is disclosed rather than
  described as a clean container exit. A fresh offline container validated
  both outputs and the original container was confirmed stopped.
- GPU A152 PASS: 30.557644, score CI95% [23.684054,37.678885], paired delta 0 [0,0] versus BEST; 16 empty, one timeout, zero execution errors. P50 14.722990 s, P95 27.871445 s, peak observed memory 10.856002 GiB. Exact package cd468f2d and entrypoint 53fbe434 on Kaggle T4 FP16. Kaggle does not run Docker.
- Public634: pending after the GPU gate. The user must upload the result file
  and report its public score. A gap greater than 1.5 points from 29.68 needs
  investigation before this solution can be declared ready.
- A30: unmeasured. FP16 is fixed; see A30-RISK.md for kernel/memory differences.

Evidence: outputs/handoff/v16/image-export.json,
outputs/handoff/v16/cpu-container-01/summary.json, and the archived official
rules/portal source under outputs/l10-sources. No predicted score is claimed.
