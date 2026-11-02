# T11 thử nghiệm — acc5, C1+L3 audio offline

1. Chọn acc5 và kiểm quota GPU miễn phí hiện có. Dataset, notebook và output luôn private; không nộp portal.
2. Upload toàn bộ `outputs/kaggle/audio-c1l3-v4-01/dataset-04/` theo `upload-files.txt`. Gói chỉ có 152 dev-A và 534 audio được tham chiếu; transcript gold đã bỏ, không có dev-B/validation, supervision label/final_state hoặc weights.
3. Import `notebook.ipynb`, gắn dataset và điền DATASET_NAME. Metadata dùng `<KAGGLE_OWNER>`; chỉ thay trong bản local ngoài git, không commit danh tính/token.
4. Bật Internet cho setup; notebook pin Transformers 5.13.0 đã kiểm trên CPU. Tải đúng pin Qwen3.5-4B và Qwen3-ASR-0.6B gốc; converter chỉ đổi config/tên tensor và kiểm byte, không train hoặc đổi precision. Cần đủ đĩa cho cả checkpoint ASR gốc và bản chuyển đổi.
5. Kiểm GPU/bf16; fallback fp16 khi GPU không hỗ trợ. Tắt Internet trước cell inference. Cấu hình native + L3, L4 tắt, chưa adapter.
6. Chạy 152 mẫu một lần. ASR cho toàn bộ history và agent nằm trong watchdog cứng 30 giây; mỗi mẫu một ToolEnv, giữ actual calls. Dừng giữa tool có thể để state chưa xác định và được báo rõ.
7. Nếu session ngắt, giữ nguyên model, artifact và watchdog; chỉ resume cell đo với provenance khớp. Không xóa attempt hoặc chọn kết quả đẹp hơn.
8. Tải `audio-dev-a-01.*`, toàn bộ `.watchdog/`, `inference.log`, `requirements-measured.txt` về `outputs/kaggle/audio-c1l3-v4-01/results/`. Chỉ báo aggregate; scorer chạy local để không upload nhãn.
9. Dừng GPU khi xong. Bundle chỉ được coi T11 xong sau khi chạy thật trên acc5; latency cần P95 ≤25 giây và timeout ≤2%. Chưa có kết quả CUDA, G4/validation hoặc file nộp portal đã xác nhận.

Trạng thái: đã chuẩn bị, chưa upload/chạy. Byte tensor ASR gốc đã kiểm local; frontend nay dùng prompt forced-language đúng Qwen gốc, tokenizer/RoPE và 4 audio tổng hợp đã đối chiếu trên CPU. Chỉ src/lifemate/asr.py khác snapshot gold, đã ghi trong bundle. Các kiểm tra này không thay thế CUDA/parity. Prediction dùng định dạng JSONL của runtime LifeMate; định dạng portal cuối còn phải đối chiếu hướng dẫn BTC. Khi best đổi, tạo job mới, giữ nguyên job này.

Runtime chỉ kiểm initial-state hash qua chính ToolEnv của mẫu; verifier không mở file environment để hash. Provenance và resume nằm trong run.json.
