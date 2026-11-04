# HANDOFF v7.2 Phiên B (Train) — 2026-11-04T10:18:42+07:00
## Job Kaggle đang chạy
- B ACTIVE theo codex-v7.1-B.md và codex-v7.2-accounts.md; lịch B đúng id ACTIVE. Không dọn disk, không model Mac, không sửa state/reservation A/C.
- acc4 v6-ft-main-epoch-01 RUNNING lúc09:59:33; tiến độ cuối xác minh179/307 update, budget đến khoảng11:32:56. Kiểm tiếp không trước10:14:33.
- Smoke common-s2-01 trên acc5 COMPLETE; đủ2 ví dụ/47 completion token, đúng T4×2, FP16 và tất cả pip/torch của train, loss0,2190969 chỉ là smoke.
- acc6/acc7: CPU smoke private đã push với claim B; GPU smoke ≤5 phút sẽ gửi sau khi CPU COMPLETE. B đang giữ đúng3 tài khoản gồm acc4.
- Fast48 đã preflight4 PASS; chờ onboarding xong để chọn lại tài khoản đủ quota lớn nhất, chưa push.
## Model đã giao cho A
- llm-ft-fast-01: kaggle_source PEFT checkpoint-000131, hash adapter/config/progress đã kiểm trên Kaggle, heldout gốc0,088440794. Chưa có đánh giá agent CUDA.
- asr-ft-epoch2-01: nguồn FP16 asr-lora-result/merged-asr, weight301ea95a… và7artifact đã kiểm. Metadata native và local chuẩn hoá có bộ hash riêng.
- Registry giữ nguyên đánh giá A; không đổi BEST. Quyền truy cập nguồn private chéo tài khoản phải xác minh; không tải trọng số gộp9GB về Mac.
## Đã xong
- Áp dụng dùng chung acc1–acc7, bỏ cơ chế đọc/nhường accounts.json cũ. Mỗi phiên tối đa3 claim bận, chọn quota lớn nhất đủ job+3h; khóa mkdir và state atomic.
- Đã nhập claim B main/acc4 và smoke/acc5. Smoke đã terminal và xác minh output nên claim acc5 đổi done dưới cùng khóa; giữ nguyên claim A/C.
- Common smoke đã ghi đúng1 journal row; kiểm input hash, checkpoint, runtime, GPU/dtype, completion token và loss hữu hạn. GPU dùng0,09h theo quota làm tròn.
- Helper claims có kiểm không sửa claim phiên khác, quota/idle/reserve/max3, khóa cạnh tranh và hồi phục khóa>10phút. 500 unittest PASS; Ruff lint/format339 file PASS; log outputs/logs/v7-b-tests-24.log.
- Fast48 chỉ thêm số ví dụ từ2 lên48, cùng input/runtime; không dùng loss smoke để chọn model hay suy chất lượng agent.
## Kế tiếp
- B2: main terminal thì tải metadata trước, lấy checkpoint mới nhất/best cùng optimizer/RNG; resume bằng prepare_p2_llm_continuation.py nếu chưa đủ epoch. Không train lại từ đầu hay đổi provenance.
- Main xong chọn minimum heldout train, gộp trên Kaggle và giao llm-ft-main-01 bằng nguồn private đã kiểm hash/tensor/lớp.
- B3: fast48 sau smoke đạt; main48 sau B2. Chỉ so khi cùng token hash, runtime/GPU/dtype và dữ liệu48 ví dụ train-heldout; A quyết bằng agent audio.
- B4: ASR-mix4 đã render178 ASR riêng, cap8072, heldout91 nguyên byte. Chờ B2/chọn config; BEST training_render_needed=false, nếu true ưu tiên render mới. Không LR5e-5 khi thiếu dấu overfit.
- Theo v7.2, trước push kiểm claims+inventory+quota dưới mkdir lock; ưu tiên A đánh giá rồi B resume rồi C deploy rồi B biến thể. Không push trùng, không lấy claim của phiên khác.
## Giờ GPU
- acc5 sau common smoke dùng2,45/còn27,55h; delta0,09h. Các quota trước phải đo lại khi claim. Reset07/11 07:00VN theo quota API.
- acc4 main còn chạy; cập nhật giờ thực sau terminal. Không dùng training wall time thay quota khi thiếu mẫu trước/sau.
## Việc người dùng làm
- Với notebook/dataset private đã push: mở Share, thêm group Zalo AI Challenge 2026 quyền xem. Link chỉ trong metadata local và train-state/share_actions, không commit danh tính.
- Common-s2-01 đã gửi trước; fast48 chưa push tại lúc ghi handoff, sẽ cập nhật ngay khi có kết quả gửi.
## Kiểm 7 tài khoản (snapshot v7.2)
| Tài khoản | Token OK | CLI OK | GPU OK | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | OK | OK | Đã có run T4×2 | 22.70 | A control đang chạy |
| acc2 | OK | OK | Đã có run T4×2 | 22.85 | Rảnh ở lần kiểm inventory |
| acc3 | OK | OK | Đã có run T4×2 | 25.72 | A trial đang chạy |
| acc4 | OK | OK | Đã có run T4×2 | 20.15 | B train chính đang chạy |
| acc5 | OK | OK | Đã có run T4×2 | 27.55 | Common smoke đã xong |
| acc6 | OK | OK | Chờ smoke | 30.00 | B đã push CPU smoke; chờ xác minh GPU/Internet |
| acc7 | OK | OK | Chờ smoke | 30.00 | B đã push CPU smoke; chờ xác minh GPU/Internet |
