# T6-K — acc3, t6k-lora-c1l3-lr5e5

1. Chọn acc3, kiểm quota hiện có và một GPU miễn phí. Dataset, notebook và output đều private. Acc3 chỉ chạy khi loại GPU/dtype khớp acc2.
2. Upload toàn bộ `outputs/kaggle/t6k-lora-c1l3-lr5e5/dataset-02/` thành dataset private. Bộ này chỉ có3389 train+162 loss-heldout từ train gốc, không dev-B/validation hoặc raw label/final_state.
3. Import `notebook.ipynb`, gắn dataset và điền DATASET_NAME. Metadata dùng `<KAGGLE_OWNER>`; chỉ thay trong bản local ngoài git, không commit danh tính hoặc token.
4. Chạy setup có Internet để cài package và tải HF revision đã pin. Xem GPU và khả năng bf16; fp16 là fallback có GradScaler. LR=5e-05,rank16,alpha32,dropout0.05,16 layers,batch1,accum8,cap8072,1 epoch.
5. Tắt Internet rồi chạy train. Loss chỉ tính completion; eval token-weighted và checkpoint mỗi100 bước, patience3. Log chỉ in aggregate; model quality chưa được xác minh.
6. Nếu session gần hết hạn, tải checkpoint gần nhất rồi resume trên session/tài khoản khác với cùng code/model/data/config/dtype. Điền RESUME_CHECKPOINT, không sửa dữ liệu hoặc ghi đè summary đã xong.
7. Nếu OOM/lỗi, giữ log và checkpoint; không tự giảm layer hoặc đổi dữ liệu trong cùng run. Mỗi lần chỉnh là một thí nghiệm riêng.
8. Tải toàn bộ `lora-result`, `training.log`, `requirements-measured.txt` về `outputs/kaggle/t6k-lora-c1l3-lr5e5/results/`; giữ optimizer/RNG để resume. Adapter tốt nhất nằm ở progress.best_checkpoint.
9. Dừng GPU khi xong. Không nộp portal; T7 phải đo gold/audio và các guard trước khi giữ adapter.

Trạng thái: chuẩn bị, chưa upload/chạy. Acc2 LR1e-4; acc3 chỉ đổi LR thành5e-5, cùng data/renderer/model. Kiểm giới hạn session hiện hành trong [Kaggle Notebooks](https://www.kaggle.com/docs/notebooks); hướng dẫn hiện tại nêu12h CPU/GPU, nhưng quota còn lại phải xem trực tiếp tài khoản. Không giả định quota của6 tài khoản.
