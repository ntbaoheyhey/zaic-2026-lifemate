# Kaggle account pool — acc21 authorized, 13 November 2026

The user supplied 14 token occurrences across the current account-addition messages.
There are nine unique tokens: eight match existing accounts, and one authenticates
as a distinct new account, acc21. All 21 pool identities were checked live and are
distinct. The four ignored account maps are synchronized. Credentials remain in
0700 directories with 0600 token files outside Git.

Acc21 passed the private, no-data T4x2/CUDA/Internet probe with verified competition
group Editor access. It consumed 0.007385 GPU hours, below the 0.1-hour cap, leaving
24.502551 GPU hours at 14:39 VN. Fresh inventory, quota and source-access checks
still apply before each launch. Existing accounts and their jobs are preserved.
The shared selector and poller now accept acc21; seven targeted tests and Ruff pass.
Registration evidence: `outputs/handoff/v22/account-pool-addition-20261113.json`.

# Kaggle account pool — acc17 authorized, 11 November 2026

The newest user credential is a distinct seventeenth authenticated account. At22:33VN acc17 has30GPUh/0reserved;credentials remain outside Git with0700directory/0600token. Shared selector/poller integration passes1708tests/35skips and Ruff. Its private no-data CUDA/Internet probe completed and passed at23:00VN:T4x2,tensor operation and Internet verified,competition-group Editor confirmed. Probe cost0.0080025GPUh<=0.1;remaining29.9919975h. Preserve its existing CPU-only draft;do not repeat the probe. One job/account and per-source private access checks remain unchanged. Evidence:work/v208-account-17/registration.json,integration.json.

# Kaggle account pool — acc16 authorized, 11 November 2026

The user added a distinct sixteenth account. Acc16 authenticates with30.00GPUh and0reserved at21:57VN;credentials remain outside Git with0700directory/0600file. The shared selector and poller support16accounts after1705tests/35skips and Ruff PASS. Its private no-data CUDA/Internet probe completed and passed at22:22VN:T4x2,tensor operation and Internet verified,group Editor confirmed. Cost0.007361944GPUh<=0.1;remaining29.992638h. Do not repeat the probe. Source permissions remain individual. Evidence:work/v208-account-16/registration.json,integration.json,status.json.

# Kaggle account pool — acc14/acc15 authorized, 11 November 2026

The user added two accounts in the current chat. The pool is now acc1–acc15 with15distinct authenticated identities. Acc14 and acc15 pass private T4x2/CUDA/Internet probes, with competition-group Editor verified. At15:50VN the remaining quotas are24.023852h and29.164322h (53.188174h combined); probes used0.013904h total,each below0.1h. Credentials stay outside the repository in0700directories/0600files;the ignored account map and shared selector/poller are integrated. Full1669tests/33skips and tracked-file Ruff pass;training9c1adbc is merged.

One job per account, fresh live inventory/quota and per-source access checks remain required. Private training inputs may be shared with the authorized accounts only as needed; CUDA readiness does not establish every source permission. No global job-count cap. Evidence:work/v208-accounts-14-15/quota.json,status.json and the two collected probe receipts.

# Kaggle account pool — v20.6 update, 11 November 2026

The user authorized acc11–acc13 in the current chat. All three authenticate as distinct accounts and each has 30.00 GPU hours remaining at 12:42 VN (90.00 added hours). The authorized pool is acc1–acc13. Credentials remain outside the repository with 0700 directories and 0600 token files; the ignored account map is updated.

Acc11 and acc12 pass private T4x2/CUDA/Internet probes (combined 0.01516556 GPU-h), leaving 29.992266h and29.992569h. Acc13 still has 30h quota but its probe failed before CUDA detection (nvidia-smi absent; 0 GPU-h; notebook metadata still requests GPU) and owner group sharing returned HTTP403. Its GPU readiness and group Editor access remain unverified; preserve its two external CPU kernels and private probe. Account allocation/permission cause is not yet established; no blind retry. The user's 11 November 2026 update removes the global and per-session GPU job-count cap. Existing external GPU jobs do not block launches on other idle accounts. Keep one new job per account, verify live inventory and quota under the shared claim lock, and retain every per-job GPU-hour budget and pilot gate. Preserve external jobs, including the two previously observed on acc5; that account remains ineligible for another launch while busy. Quota is not proof of a free GPU slot or private input access.

Keep inputs private. User-authorized accounts outside the competition group can receive scoped Viewer access to required resources, followed by an actual read check; preserve existing principals and the competition group Editor permission. Verify every job's inputs separately. Recent v20 notebooks also carry sealed, approved train-only bundles directly, so group membership is not intrinsically required for that input path.

Readiness evidence: `work/v207-gpu-readiness/status.json`, `work/v207-gpu-readiness/acc13-diagnosis.json`, and the three collected probe receipts.

Original registration evidence: `work/v206-accounts-11-13/quota.json`, `inventory.json`, `active-details.json`, and `access.json`. No account identity or token belongs in tracked artifacts.

# Kaggle account pool — current v18.1 status

User authorization on 09 November 2026 extends the team pool to acc1–acc10. The two new credentials use the existing ignored account mapping and separate external credential directories, with directory mode 0700 and token mode 0600. No token or account identity is stored in tracked files.

| Account | Authentication | CUDA verification | Remaining GPU hours at 15:10 VN |
|---|---|---|---:|
| acc9 | Valid | T4×2, tensor operation and Internet PASS | 29.99209 |
| acc10 | Valid | T4×2, tensor operation and Internet PASS | 29.99232 |

Existing private main200 and B1 model-source notebooks currently return403 to both new accounts. Source-dependent jobs must wait for access within the competition group; runtime verification alone does not establish dataset or notebook access.

Both private smoke notebooks have verified Editor access for Zalo AI Challenge 2026. Owner-view group names are redacted on these accounts; an existing group account verified the canonical group and cross-account access. Combined smoke cost was 0.01559 GPU hours by exclusive-account quota difference. Each new job still requires fresh quota, source access and idle-account checks under the shared claim lock.

Evidence is kept in the ignored registration, source-access and launch receipts under outputs/handoff/v18. Historical snapshots below do not restrict the current authorized pool.

# Kaggle — v11, snapshot 05/11/2026 08:15 VN

Pool acc1–acc8 dùng chung qua mkdir lock và claims atomic; P tối đa3 tài khoản.
Chọn tài khoản rảnh có quota cao nhất đủ ước tính +3 giờ; kiểm lại quota và quyền nguồn trước mọi push.

| Tài khoản | Token | CLI | GPU đã xác minh | Giờ còn lúc08:15 |
|---|---|---|---|---:|
| acc1 | OK | OK | T4×2 |20,06|
| acc2 | OK | OK | T4×2 |18,86|
| acc3 | OK | OK | T4×2 |19,69|
| acc4 | OK | OK | T4×2 |18,58|
| acc5 | OK | OK | T4×2 |23,53|
| acc6 | OK | OK | T4×2+Internet |26,62|
| acc7 | OK | OK | T4×2+Internet |22,79|
| acc8 | OK | OK | T4×2+Internet |27,14|

Acc6 kiểm lại v8-r-acc6-gpu-recheck-01 PASS04/11 15:28, đã gỡ unavailable; không có claim mở lúc08:15 ngày05/11. Luôn đọc claim mới trước push.
Acc7/acc8 CPU và GPU smoke private PASS. CLI không trả cờ xác minh điện thoại; GPU+Internet PASS là bằng chứng vận hành.
Số liệu từ outputs/v11-p/kaggle-readiness-live-01.json và quota-20261105-01-accN.json; quota30giờ/tuần, reset07/11/2026 07:00VN.

Theo research/lifemate/codex-v7.2-accounts.md: một GPU job/account; không dùng claimed/running/unavailable.
Khóa outputs/handoff/kaggle-claims.lockdir bằng mkdir trước mọi cập nhật; ghi atomic, kiểm inventory để tránh job chưa claim.
CLI list không trả status kernel; status cùng job cách≥10phút. Không push trùng hoặc sửa job R.
Dùng CLI trong venv Kaggle riêng, KAGGLE_API_TOKEN đọc từ access_token theo kaggle/accounts.local.json; không in token/danh tính.
Metadata owner chỉ ở output local ignore; không commit credential. Notebook/dataset private; không dùng --public hoặc xoá version cũ.
Preflight4 và CPU2 trước push; so T4×2/FP16/pip giống control, không upload nhãn/final_state.
Theo yêu cầu người dùng 05/11/2026: chỉ chia sẻ dataset/notebook thuộc ZAIC vào group Zalo AI Challenge 2026, quyền Editor cho cả hai loại. Dùng Kaggle SDK IAM (GetIamPolicy/SetIamPolicy) với token riêng từng acc; giữ private, bảo toàn quyền khác và đọc lại để xác minh. Không dùng browser; không đưa tài nguyên ngoài ZAIC vào group.

Nguồn LLMmain/ASR2 đọc được danh sách trên8acc; acc8 tải4metadata nhỏ, hash đúng pins V2. Đây là bằng chứng tại08:18, chưa claim hoặc bảo đảm runtime mount; kiểm lại khi push.

User update 06/11/2026: automatically apply and verify ZAIC group sharing immediately after each private dataset create/version and notebook push. This is standing authorization, not a manual user step. Follow `kaggle/ZAIC-SHARING.md`; retain Editor for both resource kinds under the prior explicit05/11 preference.
