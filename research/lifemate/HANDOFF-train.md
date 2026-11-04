# HANDOFF v7 Phiên B (Train) — 2026-11-04T09:07:20+07:00
## Job Kaggle đang chạy
- Người dùng đã cho tiếp tục việc B và huỷ yêu cầu dọn disk; B ACTIVE, lịch lifemate-v7-b-ti-p-t-c-m-i-gi ACTIVE với prompt Kaggle-only. Không sửa trạng thái A/C.
- acc4 v6-ft-main-epoch-01 RUNNING lúc 09:01:50 ngày 04/11; gửi 00:32:56, tổng 307 update, budget 11 giờ. Chưa có tiến độ mới xác minh; kiểm mỗi 15 phút, không push lại.
- acc2 v6-ft-fast-epoch-01 COMPLETE, 131/131; acc5 v7-b-asr2-epoch-01 COMPLETE, 792/792. Inventory mới nhất không có notebook lạ chạy sau chúng.
- acc2 v7-b-fast-merge-s1-02 SUBMITTED private trên T4×2: gói 3,29MB, kernel_sources trỏ output fast, preflight4 PASS; đang chờ smoke. Bản chuẩn bị s1-01 giữ trong outputs, không chạy.
## Model đã giao cho A
- llm-ft-fast-01: local FP16/MLX4 lịch sử, selected131 heldout 0,088440794, 124 lớp/426 tensor text đã kiểm; kaggle_source đang chuẩn bị, chưa có đánh giá audio.
- asr-ft-epoch2-01 đã bổ sung kaggle_source private trong models.json: asr-lora-result/merged-asr của kernel epoch. Fresh remote run/summary khớp bản tải trước, 7 artifact hash đúng, weight 301ea95a… trùng local FP16.
- Metadata native ASR trên Kaggle khác config/tokenizer đã chuẩn hoá local; registry giữ riêng hai bộ hash. Quyền đọc chéo tài khoản cần Share group; chưa xác nhận bằng acc1/acc3 vì không thuộc B.
- ASR2 CER/agent Mac cũ chỉ lịch sử; đánh giá CER heldout350/dev-A152 trên Kaggle còn chờ. Giữ mọi đánh giá A cũ, không đổi BEST.
## Đã xong
- Đọc lại follow-up; bật lịch đúng id với chính sách Kaggle-only. Không chạy model, gộp hoặc conversion trên Mac; không dọn disk.
- Đã thêm runner/preparer export: chọn checkpoint theo minimum heldout, ràng buộc run/hash/provenance, nguồn kernel private, kiểm base và từng lớp bằng exporter đã có.
- Smoke mới kiểm source thực + base hash + synthetic exact merge trên Kaggle trước gộp đầy đủ. GPU smoke không chứng minh chất lượng audio.
- 496 unittest PASS; Ruff lint/format 334 file PASS; preflight4 notebook hash ea62dc40ce0f… PASS. Log outputs/logs/v7-b-tests-22.log.
## Kế tiếp
- Theo dõi private v7-b-fast-merge-s1-02 trên acc2; smoke PASS mới chuẩn bị full export từ cùng runtime/source. Không tải model gộp 9GB về Mac.
- Khi main terminal: tải metadata/checkpoint cần thiết, kiểm provenance/hash; nếu chưa đủ epoch thì resume cùng GPU/dtype/pip/source/data, giữ optimizer/RNG và best checkpoint.
- acc5 còn rảnh: common-heldout s2 cũ chưa push, phải preflight lại hash cuối. Cần so fast/main trên common 48 ví dụ train-heldout trước chọn cấu hình ASR-mix4.
- ASR-mix4 đã render nhưng chưa push; BEST training_render_needed=false lúc đọc. Nếu A bật thì ưu tiên render lại prompt mới. Không thử LR5e-5 khi chưa có dấu overfit.
- Cập nhật models.json atomic khi nguồn LLM Kaggle đã qua kiểm; theo dõi kết quả A qua origin/codex/lifemate-autopilot, không journal trùng run A.
## Giờ GPU
- Đo mới 04/11 khoảng09:04 VN: acc2 còn22,91; acc4 còn21,09; acc5 còn27,64 giờ. Tổng71,64; acc4 đang chạy nên quota còn giảm.
- Reset đã ghi07/11 07:00 VN; chỉ acc2/acc4/acc5, không tự lấy tài khoản A/C.
## Việc người dùng làm
- Các notebook/dataset private đã push trước: acc2 fast, acc4 main, acc5 ASR2 smoke/epoch; mở Share thêm group Zalo AI Challenge 2026 quyền xem. Link chỉ trong metadata local/train-state, không commit danh tính.
- Mới push acc2 v7-b-fast-merge-s1-02, notebook và dataset: mở Share thêm group Zalo AI Challenge 2026 quyền xem; link đầy đủ ở outputs/train-state.json → share_actions.
