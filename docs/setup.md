# Cài đặt và kiểm tra bộ kit

## 1. Clone repo sau khi được cấp quyền

```bash
git clone https://github.com/ntbaoheyhey/zaic-2026-lifemate.git
cd zaic-2026-lifemate
```

Các script audit hiện chỉ dùng Python standard library; Python 3.10+ đáp ứng yêu cầu runtime BTC. Chưa cần tải weights, GPU hoặc cài dependency ML để chạy audit.

## 2. Trỏ đến dữ liệu của bạn

Tải và giải nén bộ kit từ kênh chính thức. Thư mục gốc phải chứa `VERSION`, `train/`, `public_test/`.

```bash
export LIFEMATE_DATA_ROOT="/absolute/path/to/train+public_test"
```

Thay đường dẫn ví dụ bằng thư mục trên máy bạn. `.env.example` chỉ là mẫu ghi cấu hình; script chưa tự đọc file `.env`.

## 3. Audit cấu trúc và audio header

```bash
python3 research/lifemate/profile_dataset.py \
  --root "$LIFEMATE_DATA_ROOT" \
  --output outputs/dataset-profile.json
```

Script đọc input/schema và header WAV, xuất thống kê tổng hợp. Nó không đọc trực tiếp state files, không transcribe hay gán nhãn public test.

## 4. Kiểm tra gold train bằng runtime BTC

```bash
python3 research/lifemate/audit_train_replay.py \
  --root "$LIFEMATE_DATA_ROOT" \
  --output outputs/train-replay-audit.json
```

Đây là replay đáp án train để kiểm tính nhất quán; không phải baseline hoặc scorer chính thức. Với v3.2.0 đã kiểm tra: 1.545 mẫu, 3.541 call, không có schema rejection hoặc state/result mismatch.

## 5. Chạy baseline

Theo [hướng dẫn baseline đầu tiên](first-baseline.md) để cài môi trường, tải checkpoint cố định, tạo split, chạy agent và đánh giá. Backend Mac dùng MLX; backend NVIDIA dùng Transformers. ASR hiện ghép qua transcript mapping và chưa có trong CLI.

Đừng đưa bộ kit vào repo. `outputs/` đã được ignore; chia sẻ báo cáo tổng hợp trong Issue thay vì raw data.
