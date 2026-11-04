# HANDOFF v7.2 Phiên B (Train) — 2026-11-04T11:26:53+07:00
## Job Kaggle đang chạy
- B ACTIVE theo lệnh tiếp tục11:21; user_paused=false, đúng lịch B ACTIVE. Tiếp tục B1–B5, không tạo job trùng.
- acc4 v6-ft-main-epoch-01 RUNNING lúc11:21:04; log gần nhất191/307 update lúc10:32. Budget dự kiến đến11:32:56; kiểm lại từ11:36:04, lấy metadata/checkpoint trước resume.
- Smoke common-s2-01 trên acc5 COMPLETE; đủ2 ví dụ/47 completion token, đúng T4×2, FP16 và tất cả pip/torch của train, loss0,2190969 chỉ là smoke.
- acc7 CPU/GPU PASS T4×2 và Internet; claim done. acc6 GPU ERROR thiếu nvidia-smi dù remote metadata T4×2; claim failed + unavailable, chờ kiểm quyền GPU/phone.
- Fast48 private đã PUSH acc7 lúc11:23:08 sau dataset READY, claim mới và preflight4 cùng hash3b551602…; budget4200giây, kiểm từ11:38:08. Claim trước khi dừng vẫn released, không sửa lịch sử.
## Model đã giao cho A
- llm-ft-fast-01: kaggle_source PEFT checkpoint-000131, hash adapter/config/progress đã kiểm trên Kaggle, heldout gốc0,088440794. Chưa có đánh giá agent CUDA.
- asr-ft-epoch2-01: nguồn FP16 asr-lora-result/merged-asr, weight301ea95a… và7artifact đã kiểm. Metadata native và local chuẩn hoá có bộ hash riêng.
- Registry giữ nguyên đánh giá A; không đổi BEST. Quyền truy cập nguồn private chéo tài khoản phải xác minh; không tải trọng số gộp9GB về Mac.
## Đã xong
- Áp dụng dùng chung acc1–acc7, bỏ cơ chế đọc/nhường accounts.json cũ. Mỗi phiên tối đa3 claim bận, chọn quota lớn nhất đủ job+3h; khóa mkdir và state atomic.
- Đã nhập claim B main/acc4 và smoke/acc5. Smoke đã terminal và xác minh output nên claim acc5 đổi done dưới cùng khóa; giữ nguyên claim A/C.
- Common smoke đã ghi đúng1 journal row; kiểm input hash, checkpoint, runtime, GPU/dtype, completion token và loss hữu hạn. GPU dùng0,09h theo quota làm tròn.
- Helper claims có kiểm không sửa claim phiên khác, quota/idle/reserve/max3, khóa cạnh tranh và hồi phục khóa>10phút. 499 unittest PASS; Ruff lint/format343 file PASS; log outputs/logs/v72-b-tests-26.log.
- Fast48 chỉ đổi2→48 ví dụ, cùng input/runtime; acc7 quota30h khi claim, cao nhất đủ điều kiện và dự phòng3h. B đang giữ2 tài khoản; không coi smoke là chất lượng agent.
## Kế tiếp
- B2: main terminal thì tải metadata trước, lấy checkpoint mới nhất/best cùng optimizer/RNG; resume bằng prepare_p2_llm_continuation.py nếu chưa đủ epoch. Không train lại từ đầu hay đổi provenance.
- Main xong chọn minimum heldout train, gộp trên Kaggle và giao llm-ft-main-01 bằng nguồn private đã kiểm hash/tensor/lớp.
- B3: tải fast48 khi terminal, xác minh checkpoint/hash/runtime và đủ48 ví dụ; main48 sau B2. Chỉ so cùng token hash/GPU/dtype/pip; A quyết bằng agent audio.
- B4: ASR-mix4 đã render178 ASR riêng, cap8072, heldout91 nguyên byte. Chờ B2/chọn config; BEST training_render_needed=false, nếu true ưu tiên render mới. Không LR5e-5 khi thiếu dấu overfit.
- Theo v7.2, trước push kiểm claims+inventory+quota dưới mkdir lock; ưu tiên A đánh giá rồi B resume rồi C deploy rồi B biến thể. Không push trùng, không lấy claim của phiên khác.
## Giờ GPU
- acc5 sau common smoke dùng2,45/còn27,55h; delta0,09h. Các quota trước phải đo lại khi claim. Reset07/11 07:00VN theo quota API.
- acc4 main còn chạy; cập nhật giờ thực sau terminal. Không dùng training wall time thay quota khi thiếu mẫu trước/sau.
## Việc người dùng làm
- Notebook/dataset fast48 trên acc7 và các mục đã push: mở Share, thêm group Zalo AI Challenge 2026 quyền xem. Link ở train-state/share_actions local, không commit danh tính.
- Người dùng kiểm phone verification/quyền GPU acc6; chưa dùng acc6 tới khi smoke GPU đạt. Share các smoke mới cho group Zalo AI Challenge 2026.
## Kiểm 7 tài khoản (quét theo yêu cầu10:25 VN)
| Tài khoản | Token OK | CLI OK | GPU OK | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | OK | OK | Đã có run T4×2 | 22.28 | A control đang chạy |
| acc2 | OK | OK | Đã có run T4×2 | 22.85 | Rảnh ở lần kiểm inventory |
| acc3 | OK | OK | Đã có run T4×2 | 25.3 | A trial đang chạy |
| acc4 | OK | OK | Đã có run T4×2 | 19.73 | B train chính đang chạy |
| acc5 | OK | OK | Đã có run T4×2 | 27.55 | Common smoke đã xong |
| acc6 | OK | OK | ERROR / unavailable | 30.00 | Thiếu nvidia-smi dù yêu cầu T4×2; kiểm phone/GPU, chưa dùng |
| acc7 | OK | OK | PASS T4×2 + Internet | 30.00 | CPU và GPU smoke private đều PASS |
