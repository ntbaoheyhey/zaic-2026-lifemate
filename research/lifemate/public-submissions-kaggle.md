# Submission public trên Kaggle

Các notebook/dataset luôn private. Bảng ghi tiến độ tạo file từ bộ public634; không dùng prediction hoặc điểm public để tuning.

| Job | Khởi chạy VN | Cấu hình | Tài khoản/GPU/dtype | Trạng thái kiểm gần nhất | Gate | File nộp |
|---|---|---|---|---|---|---|
| v7-a-pub-asr2-trial-01 | 04/11/2026 08:51:27 | C1+L3+E5+L5+ASR2, LLM gốc, watchdog30 | acc3 / T4×2 / FP16 | RUNNING lúc08:51:28; version1 private | Người dùng cho phép bỏ gate cho đúng trial này; chưa PASS | Chưa có; chờ job và make_submission/validate634 |

- Job tự smoke5 dev-A trước full634; giữ actual calls, kiểm source/model/runtime và không đưa nhãn/final_state vào input.
- Reference smoke20:3 timeout/20, P9530,298935giây,0 lỗi thực thi; không coi là gate chất lượng đạt.
- Provenance và trạng thái local: `outputs/kaggle/v7-a-pub-asr2-trial-01/run.json`; output dự kiến: `outputs/kaggle/v7-a-pub-asr2-trial-01/results`.
- Yêu cầu `pub-asr2-kaggle-request-01` đã được A tiếp quản và khởi chạy; C không tạo trùng. A lưu HANDOFF rồi dừng, không có lịch mới.
- Người dùng Share notebook/dataset cho group Zalo AI Challenge 2026 quyền xem và tự nộp portal khi file được validate PASS.
