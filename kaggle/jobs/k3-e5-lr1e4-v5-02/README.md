# T6-K — acc2, best C1+L3+E5

1. Kiểm quota GPU miễn phí và chọn acc2. Dataset/notebook/output phải private; không chi tiền.
2. Dùng lại dataset private `lifemate-k3-e5-lr1e4-v5-01`; chỉ có 2450 train +91 loss-heldout từ train gốc. E5 prefix đã render sẵn, không có dev-B/validation hoặc raw label/final_state envelope.
3. Điền OWNER trong metadata local ngoài git rồi push notebook mới. Dataset mount được tìm dưới input root và phải có đúng một manifest; không commit tài khoản/token.
4. Setup có Internet: tải đúng checkpoint HF pin; dùng Transformers 5.13.0 và PEFT 0.18.1. Ghi GPU, bf16/fp16 và pip freeze. Acc2/acc3 phải cùng GPU/dtype/versions.
5. Tắt Internet. Notebook chạy smoke 50 optimizer updates trước; nếu lỗi thì giữ artifacts và không chạy full. Smoke không chứng minh quality.
6. Khi smoke qua, main tự resume checkpoint step50 sang output mới; tổng vẫn một epoch, không lặp lại microbatch đã đi qua. LR=0.0001, rank16/alpha32, dropout0.05,16 layers,batch1,accum8,cap8072.
7. Eval token-weighted/checkpoint mỗi100 update, patience3. Nếu ngắt session, điền RESUME_CHECKPOINT rồi chạy phần resume với source/model/data/config/dtype khớp; không rewind hoặc ghi đè summary.
8. Tải lora-smoke, lora-result, hai log và requirements-measured.txt về `outputs/kaggle/k3-e5-lr1e4-v5-02/results/`; mỗi invocation một journal row khi import, không gộp smoke thành quality.
9. Dừng GPU khi xong. T7 vẫn phải chấm gold/audio và các guard trước khi giữ adapter; không nộp portal.

Renderer giữ nguyên target của các ví dụ G3-ready cũ, chỉ thêm E5 prompt rồi loại nguyên mẫu quá8072 token. Không chạy lại ASR hoặc ToolEnv replay. Hai job chỉ khác LR và job ID; chưa có train GPU nào được thực hiện.

V5: checkpoint tải trên Kaggle, kiểm SHA256/LFS và Git blob theo đúng commit HF; không upload weights Mac.

Dữ liệu run 01 được giữ nguyên. Bản 02 chỉ sửa tìm dataset trong mount lồng nhau; run 01 lỗi trước khi tải model.
