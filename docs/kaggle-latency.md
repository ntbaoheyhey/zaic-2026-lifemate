# Đo CUDA LifeMate (chuẩn bị offline)

Phiên hiện tại **chỉ chuẩn bị artifact**, theo yêu cầu không gọi AI ở nơi khác.
Chưa chạy Kaggle, chưa đo CUDA, chưa qua G5. Các lệnh GPU dưới đây dành cho
người dùng chạy sau khi quyết định sử dụng tài khoản Kaggle của mình.

Bundle chỉ có 152 mẫu dev-A gold đã bỏ label/final_state, catalog và runtime;
initial state giữ riêng để ToolEnv mở. Không có dev-B, validation hay audio.
README của BTC cấm phát tán dữ liệu: dataset, notebook và output phải private,
chỉ trong phạm vi đội thi; không đẩy bundle lên GitHub. Không thêm model/dataset.

Tạo bundle local từ **run gold hoàn chỉnh của cấu hình đã chốt** (C1 hiện tại
chỉ dùng để kiểm tra phần chuẩn bị; phải tạo bundle mới nếu cấu hình đổi):

```sh
.venv-full/bin/python scripts/prepare_cuda_latency.py \
  --root '/Users/bao/Downloads/train+public_test' \
  --reference outputs/e1-native-dev-a-gold-01.jsonl \
  --output-dir outputs/cuda-latency-c1-01
```

Script không chạy model hay upload. Nó khóa hash các file, dev-A IDs, reference
MLX, config và checkpoint HF gốc/revision từ `configs/models.json`. Parity dùng
10 ID đầu của **cùng lượt CUDA 152 mẫu**, tránh chạy thêm một lượt để chọn kết quả.

Trong Kaggle với một GPU, copy bundle sang `/kaggle/working/lifemate`, giữ nguyên
nội dung, rồi dùng ba cell shell sau. Bật Internet chỉ để cài package/tải checkpoint;
tắt Internet trước cell inference. Lưu `pip freeze` cùng kết quả để tái lập.

```sh
cd /kaggle/working/lifemate
python -m pip install -e '.[cuda]'
python -m pip freeze > /kaggle/working/requirements-measured.txt
python scripts/cuda_latency.py download --bundle . \
  --model /kaggle/working/hf-model
```

```sh
cd /kaggle/working/lifemate
CUDA_VISIBLE_DEVICES=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
python scripts/cuda_latency.py run --bundle . \
  --model /kaggle/working/hf-model \
  --output /kaggle/working/cuda-dev-a-01.jsonl --resume
```

Đọc `cuda-dev-a-01.cuda-summary.json`: tên GPU, dtype (bf16 nếu hỗ trợ, còn lại
fp16), P50/P95/max, timeout, lỗi thực thi, đỉnh CUDA allocation, số mẫu khác
ordered calls/state hash. Giữ `.run.json`, `.cuda-plan.json`, predictions/traces
riêng tư. Resume chỉ khi source/config/checkpoint/GPU provenance giống nhau.

Khác MLX có thể do 4-bit so với bf16/fp16; báo cáo còn ghi source đã đổi từ run
reference. Phải điều tra sai khác, không gọi đó là parity đã qua. Không dùng điểm
chất lượng ở đây để tune; chấm và held-out vẫn ở Mac theo budget đã đặt chỗ.

Runner hiện đo deadline **cooperative**, không chứng nhận watchdog cứng 30s hay
audio. G5 còn cần watchdog đã kiểm thử, CUDA audio của cấu hình cuối, đếm tensor
artifact cuối và các cổng chất lượng. Không suy tốc độ A30 từ T4/P100/M3.
