# Acc5 — C1+L3+E5, packaged audio entrypoint

1. Kiểm quota và dung lượng dataset thực tế của acc5. Dataset, notebook và output đều private; không chi tiền hoặc nộp portal.
2. Upload toàn bộ `outputs/kaggle/deploy-c1l3e5-v4-01/dataset/`, gồm package và dev-a-input. Package chứa checkpoint đã pin và 530 ví dụ train-only; input chỉ có 152 dev-A/534 audio, không gold transcript, dev-B/validation hoặc supervision labels.
3. Import notebook.ipynb, Add Input dataset, điền DATASET_NAME. Chỉ thay `<KAGGLE_OWNER>` trong bản metadata local ngoài git; không ghi credential/danh tính vào repo.
4. Chạy setup có Internet. Không tải model mới; giữ Torch/NumPy tương thích có sẵn trên Kaggle, pin Transformers/Accelerate được nêu và lưu pip freeze. Ghi rõ GPU, dtype, Torch/CUDA thực tế.
5. Package/model đọc trực tiếp từ input read-only, không copy thêm trọng số vào working; code nạp bằng PYTHONPATH. Tắt Internet trước cell inference. Config native+L3+E5, bank cố định, thêm tối đa 2048 token; không adapter. Chỉ một GPU được dùng.
6. Chạy đủ 152 mẫu một lần. Watchdog 30 giây bao gồm ASR/history và agent; chỉ ToolEnv đọc environment, mỗi mẫu một instance. Loader tự kiểm tensor thật và mọi package/bank hash.
7. Nếu ngắt, giữ nguyên artifact/model/bank/source/GPU. Chỉ resume dev-A với provenance khớp; không xóa attempt hoặc chọn kết quả đẹp hơn. Public/private không có auto-resume.
8. Tải e5-audio-cuda-01.*, toàn bộ .watchdog, inference.log và requirements-measured.txt về `outputs/kaggle/deploy-c1l3e5-v4-01/results/`; chấm bằng nhãn local.
9. Dừng GPU khi xong. T11 chỉ hoàn tất sau run thật trên acc5; latency cần P95≤25 giây, timeout≤2%. CUDA quality/validation và schema BTC cho failure rows vẫn chưa được xác minh.

Package đã build/kiểm CPU/meta trong Docker linux/amd64, chưa forward model trên CUDA. Image hiện dùng Torch fallback vì chưa có kernel FLA/causal-conv1d; không suy tốc độ GPU từ kiểm CPU. Dev-A input được tái dùng nguyên từ bundle C1+L3 để giữ cặp ID; code/config thực thi đến từ package E5 riêng.
