# PIPELINE-01 — chưa qua cổng timeout

C1+L3+E5+L5+ASR2 FP16, LLM gốc, watchdog 30 giây. Control Kaggle đạt
22,730263/152 nhưng có 10 timeout, vượt cổng ≤3. Ngoại lệ v7.3 chỉ cho phép
hoàn tất pipeline này; không coi cổng là PASS.

1. Import `lifemate-pipeline-01.ipynb` vào notebook Kaggle **private** mới.
2. Gắn dataset private hiện có của A0, theo `dataset_sources` trong `outputs/kaggle/v7-a-pub-asr2-trial-01/kernel/kernel-metadata.json`; không upload lại weights.
3. Chọn T4×2 và Internet cho bước cài pip/tải LLM. Notebook chỉ dùng GPU0, giống control. Runtime phải khớp Python 3.13.16, Torch 2.11.0+cu130.
4. Input mặc định là public634 đã ghim trong dataset A0, đúng `docs/submission-format.md`. Có thể cấp thư mục public riêng qua biến môi trường `LIFEMATE_INPUT`; không sửa code.
5. Chọn **Run all** trong phiên Kaggle mới. Ô đầu in hash source/checkpoint và runtime; kiểm hash sai thì dừng.
6. ASR2 checkpoint792 FP16 nằm trong dataset sẵn có. LLM gốc Qwen3.5-4B tải trên Kaggle theo revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` đã ghim trong dataset; không merge/conversion trên Mac. Sau chuẩn bị, inference chạy offline.
7. Lấy `result/submission.jsonl` và `pipeline-01-summary.json`. Notebook tự chạy ASR → agent → make_submission → validate, không điền mẫu thiếu hoặc ghi đè kết quả.
8. Smoke riêng tại `outputs/kaggle/v73-a-pipeline01-s5-01/kernel/notebook.ipynb` dùng đúng code, chỉ giới hạn 5 mẫu public đầu; **không nộp file smoke**. Không chạy lại 634 trong lượt hoàn thiện notebook này.
9. Thêm group **Zalo AI Challenge 2026** quyền xem notebook/dataset, giữ private. Người dùng tự upload submission; Docker do C bàn giao riêng.

Đây là bản tái chạy đầy đủ. Submission634 A0 đã PASS nằm ở
`outputs/kaggle/v7-a-pub-asr2-trial-01/validated-submission/submission.jsonl`.
