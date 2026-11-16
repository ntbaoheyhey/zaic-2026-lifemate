# T9 — đo CUDA C1+L3, tài khoản acc1

1. Dùng acc1 và kiểm quota GPU còn lại trong Settings. Không mua thêm tài nguyên. Mọi dataset/notebook/output phải private.
2. Tạo dataset private từ toàn bộ `outputs/kaggle/t9-latency-c1l3/dataset-02/`; danh sách nằm ở `upload-files.txt`. Bộ này không có dev-B, validation, audio, weights, supervision labels hay final_state.
3. Import `notebook.ipynb`, gắn dataset vừa tạo bằng Add Input và chọn một GPU. Nếu dùng CLI sau này, thay `<KAGGLE_OWNER>` trong bản metadata local ngoài git; tạo dataset không có `--public`.
4. Điền `DATASET_NAME`, chạy cell copy và setup. Model tải đúng HF revision đã pin; lưu loại GPU, hỗ trợ bf16 và package list.
5. Tắt Internet trong Settings trước cell inference. Chỉ đo một lần 152 dev-A gold; parity10 lấy từ cùng run. Chưa đo ASR audio.
6. Nếu ngắt, giữ toàn bộ artifacts và chỉ resume cell đo với cùng provenance. Unresolved watchdog attempt phải được kiểm, không xóa để chạy lại ID.
7. Tải về `outputs/kaggle/t9-latency-c1l3/results/`: `cuda-dev-a-01.cuda-summary.json`, `.run.json`, predictions, traces, toàn bộ `.watchdog/`, `requirements-measured.txt`.
8. Dừng GPU session khi xong. Không nộp portal, không công khai. CUDA chỉ đạt khi P95≤25s, timeout≤2%, watchdog30s và parity đã được xem xét.

Trạng thái: đã chuẩn bị; chưa upload/chạy, chưa có kết quả GPU. C1+L3 dùng native và --block-repeated-calls; L4 tắt, không adapter. Reference MLX là L3 đủ 152 mẫu; source không thay đổi so với run này. Bundle C1 cũ giữ nguyên, không phải bản khuyến nghị mới.
Nguồn quota đã kiểm ngày 03/11/2026: [Kaggle GPU usage](https://www.kaggle.com/docs/efficient-gpu-usage) và [Notebooks](https://www.kaggle.com/docs/notebooks). Quota thay đổi theo tài khoản/tài nguyên; số còn lại chỉ xác minh được khi đăng nhập. Không giả định quota tổng của 6 tài khoản.

Runtime chỉ kiểm initial-state hash qua chính ToolEnv của mẫu; verifier không mở file environment để hash. Provenance và resume nằm trong run.json.
