Nhánh CUDA đã đồng bộ best Mac C1+L3+E5+L5 (min-generation-seconds=3), tải checkpoint HF đúng revision và kiểm hash trên Kaggle. Inference offline, watchdog cứng 30 giây, một ToolEnv/mẫu; CPU preflight chạy setup thật ở bốn bố cục archive/giải nén trước mỗi notebook.

K1 sửa BatchEncoding, thêm SDPA memory-efficient opt-in. B0 vẫn chạm watchdog; B1 đầy đủ hết 15 phút khi build causal-conv1d do thiếu wheel Torch 2.11/Python 3.13. Smoke kế tiếp dùng FLA 0.6.0 cùng convolution Torch fallback, giữ Torch 2.11 và ghi rõ b1-fla. Bộ đóng gói kiểm model/ASR/few-shot pin và giữ đầy đủ flags từ BEST.

K3 cap6144 vẫn OOM backward sau khi sửa map GPU. Bậc NF4 đang chạy: bitsandbytes 0.50.2, compute FP16, hai T4, giữ 16 layer cuối/LR/dữ liệu. Đếm tensor theo hình dạng gốc, không dùng số byte nén để chứng minh giới hạn tham số. Acc3 chưa mở LR LLM thứ hai.

K5 ASR LoRA đã qua năm update T4 FP16: 31,89 giây, peak 2,04 GiB, base 782.426.112 và adapter 5.046.272 tham số. Resume checkpoint-5 đang chạy trên acc5 sau kiểm trainer/data/config/optimizer/RNG. Acc3 chạy smoke đối chứng ASR gốc; input chỉ ID/audio, CER/WER/recall tên-số chấm local sau inference, cùng GPU/dtype/source khi so adapter.

14 lượt terminal có journal, gồm mọi kết quả âm. Chưa có chất lượng CUDA đầy đủ, adapter được giữ hoặc bundle cuối. K2 đủ 152 audio trước gold; validation 0/2, không dùng dev-B. K10 chưa được kích hoạt. Image Docker v4 Torch 2.6/CUDA 12.4 chưa tương đương môi trường Kaggle đang đo.

403 unittest với LIFEMATE_DATA_ROOT, Ruff lint/format và preflight notebook đều qua. Không inference/train trên Mac. Mọi resource Kaggle private; sharing deferred theo người dùng. Lịch nhắc 15 phút đã bị xoá theo yêu cầu mới, không tạo lại. Giữ draft, không merge main.
