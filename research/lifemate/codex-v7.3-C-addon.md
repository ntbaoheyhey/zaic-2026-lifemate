# LifeMate v7.3 — Bổ sung cho Phiên C: build Docker cho PIPELINE-01

> Dán vào chat C. Mọi luật v7.1-C và v7.2 giữ nguyên. Lưu vào `research/lifemate/codex-v7.3-C-addon.md`.

Người dùng cần **pipeline đầu tiên hoàn chỉnh**. Phiên A sẽ ghi yêu cầu vào `outputs/handoff/pipeline-requests.json` (id `pipeline-01`, cấu hình C1+L3+E5+L5+ASR2, `gate_passed: false`).

1. **Ngoại lệ của người dùng:** với `pipeline-01` (và `pipeline-02` nếu A tạo), làm C4 **ngay**, không chờ BEST qua cổng hay `final_candidate`. Ghi rõ "chưa qua cổng timeout" trong README và tên release.
2. Khi thấy request: đặt `"status":"in_progress"`. Build image linux/amd64 từ runtime đã kiểm (`v7-c-py313-02`), đúng source snapshot và checkpoint A ghi, chạy offline, đọc input theo `docs/submission-format.md`, ghi `result/submission.jsonl`, watchdog 30 giây.
3. Kiểm: chạy `docker run` CPU 2 mẫu với `nice` để kiểm cấu trúc. Rồi trên Kaggle (tài khoản rảnh có claim), chạy cùng entrypoint, cùng version pip, smoke 5 mẫu dev-A audio để xác nhận ra đúng format.
4. Lưu `docker save` vào `outputs/release/pipeline-01/`, kèm SHA256 và `README.md` tiếng Việt ≤ 10 bước. Đặt `"status":"done"` cùng đường dẫn tương đối. Nhắn người dùng ≤ 6 dòng. Người dùng tự upload Drive.
5. Việc latency của C vẫn tiếp tục song song, nhưng Docker pipeline-01 được ưu tiên hơn.
