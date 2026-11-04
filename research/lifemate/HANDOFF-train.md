# HANDOFF v7.1 Phiên B (Train) — 2026-11-04T09:46:38+07:00
## Job Kaggle đang chạy
- B ACTIVE theo codex-v7.1-B.md; lịch lifemate-v7-b-ti-p-t-c-m-i-gi ACTIVE mỗi giờ, đã cập nhật prompt. Không dọn disk.
- acc4 v6-ft-main-epoch-01 RUNNING lúc 09:38:12 ngày 04/11, gửi 00:32:56; tổng 307 update, budget 11 giờ. Lần log 09:42 chưa trả nội dung; không suy đoán tiến độ.
- acc2 fast COMPLETE 131/131; smoke v7-b-fast-merge-s1-02 COMPLETE, đã tải run.json và xác minh smoke-complete trên T4×2 FP16.
- acc5 ASR2 COMPLETE 792/792; v7-b-llm-common-s2-01 SUBMITTED private version1 lúc 09:45:56, T4×2, smoke2 mẫu; kiểm từ 10:00:56.
## Model đã giao cho A
- llm-ft-fast-01 đã có kaggle_source adapter checkpoint-000131 trong models.json; hash adapter a57464e4… và config 095615fc…; heldout 0,088440794.
- Smoke Kaggle đã kiểm checkpoint/optimizer hash, heldout selection, bundle và base pin; A có thể nạp adapter bằng PEFT. Chưa có điểm agent CUDA, không đổi BEST.
- asr-ft-epoch2-01 đã có nguồn FP16 asr-lora-result/merged-asr trên acc5 từ 09:05; weight 301ea95a… và bảy artifact hash đã kiểm. Giữ riêng metadata native và bản local chuẩn hoá.
- Quyền truy cập chéo tài khoản chưa xác minh; cần Share group. Không tải model gộp về Mac rồi upload lại.
## Đã xong
- Lưu nguyên yêu cầu vào research/lifemate/codex-v7.1-B.md và cập nhật AGENTS; v7.1 ưu tiên phần xung đột.
- B0: ghi atomic outputs/handoff/accounts.json nhường acc2 cho C sau khi smoke B COMPLETE. Muốn dùng lại phải yêu cầu trả và chờ C ghi trả.
- B1: nguồn LLM fast/ASR2 đã sẵn sàng trong registry, giữ nguyên đánh giá A và metadata cũ. Mỗi run đúng một journal row.
- git fetch origin; A chưa có quyết định mới cho LLM fast, chưa có dấu overfit để thử LR5e-5.
- Chuẩn bị notebook fast48 mới: 496 unittest, Ruff lint/format336 file và preflight4 PASS; hash3b5516024e39…; chưa push, chờ smoke s2 đạt.
## Kế tiếp
- B2: theo dõi main mỗi 15 phút; khi terminal tải metadata trước, lấy checkpoint mới nhất và best có hash, resume bằng prepare_p2_llm_continuation.py nếu chưa đủ epoch.
- Giữ cùng GPU, dtype, version, source, data, optimizer/RNG. Không sửa source job đang chạy hoặc push trùng.
- Main xong: chọn heldout tốt nhất, gộp trên Kaggle, giao llm-ft-main-01 bằng kaggle_source.
- B3 smoke s2 đã qua preflight4 hash158441073f42… và push; tải metadata khi terminal. Fast48 chạy sau smoke khi acc5 rảnh; main48 chạy sau B2, chỉ so khi token hash/runtime/GPU/dtype trùng.
- B4: ASR-mix4 đã render, 178 ASR riêng, cap8072, heldout91 giữ nguyên. BEST training_render_needed=false; cờ true ưu tiên render prompt mới.
- Dừng nhánh khi A bỏ hai model liên tiếp; không dùng dev/public chọn checkpoint.
## Giờ GPU
- Quota acc5 kiểm lại trước push lúc09:43: còn27,64 giờ. acc2/acc4 lần09:02 còn22,91/21,09 giờ; acc4 còn giảm, acc2 đã nhường C.
- Reset đã ghi07/11 07:00 VN. Không job dài nếu dưới3 giờ.
## Việc người dùng làm
- Notebook/dataset private acc2 fast và smoke merge, acc4 main, acc5 ASR2: mở Share thêm group Zalo AI Challenge 2026 quyền xem.
- Mới gửi acc5 v7-b-llm-common-s2-01: notebook/dataset private, mở Share thêm group Zalo AI Challenge 2026 quyền xem. Link chỉ trong metadata local/train-state.
