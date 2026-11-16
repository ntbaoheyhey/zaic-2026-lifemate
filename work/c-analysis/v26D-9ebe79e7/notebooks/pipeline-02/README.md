# Pipeline-02 — main E5 + ASR2

BEST hiện tại: C1+L3+E5+L5+ASR2+MAIN200. V2 dev-A T4×2/FP16 đạt
27,404971 điểm, tăng 4,674708; timeout 3/152 và empty đúng 6/11.
CI95 của mức tăng là [-0,274671; 10,176261]. A30 chưa đo.

## Notebook và submission

Ba thư mục part1–part3 chứa notebook/metadata đã chạy của S (chỉ định dạng Ruff):
211 + 211 + 212 = 634 mẫu public. Không chạy lại cùng cấu hình.
AST mã thực thi khớp, trừ thứ tự các import độc lập; chuỗi trạng thái lịch sử được giữ nguyên; câu “chưa đánh giá”
là trạng thái lúc S tạo notebook, trước khi P chốt V2. Bằng chứng hiện tại nằm ở
provenance.json. Toàn bộ 60 file của gói S khớp gói V2; V2 chỉ thêm runner đánh giá
paired_main_audio.py và cấu hình kiểm runtime.

Kết quả đã có: outputs/submissions/sub-main-e5-01/submission.jsonl.
make_submission và validate PASS; đủ 634 ID, không điền mẫu thiếu, 9 timeout.
SHA-256: 62d7b56f591092017f539817ee422a9481238fc71038ac9284593bf3d7a5ce29.
Điểm public 26,44 chỉ là đối chiếu; không dùng chọn cấu hình.

Để kiểm lại và ghép đúng ba run gốc vào một thư mục mới:

```sh
PYTHONPATH=src:scripts .venv-full/bin/python scripts/collect_sub_main_e5.py \
  --root "$LIFEMATE_DATA_ROOT" \
  --job outputs/kaggle/lifemate-sub-main-e5-part1-04 \
  --job outputs/kaggle/lifemate-sub-main-e5-part2-04 \
  --job outputs/kaggle/lifemate-sub-main-e5-part3-04 \
  --output outputs/submissions/pipeline-02-recheck
```

Collector kiểm coverage, hash, runtime, watchdog30, actual calls và claim đã hoàn tất.
Dùng thư mục output chưa tồn tại; không sửa hoặc ghi đè output gốc.

Muốn tái chạy notebook: import từng notebook, gắn đúng dataset_sources và
kernel_sources trong metadata, giữ private, T4×2 và runtime đã ghim. Không push vào
slug cũ hoặc chạy trùng; phải có claim, quota, CPU2 và preflight4 theo luật tài khoản.
Người dùng thêm group **Zalo AI Challenge 2026** quyền xem notebook/dataset.

## Docker

Gói local nằm ở outputs/release/pipeline-02; image lifemate:pipeline-02-main-e5.
62 file khớp hash gói V2, LLM 4.539.265.536 + ASR 782.426.112 = 5.321.691.648 tensor elements.
Đọc verification.json và README.md trong gói để biết phạm vi kiểm tra Docker.
Source tự chọn FP16 trên T4, có thể chọn BF16 trên A30; chưa xác nhận A30.
Người dùng tự nộp submission/Docker.
