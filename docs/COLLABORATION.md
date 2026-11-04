# Cùng phát triển LifeMate

Nhánh tích hợp là `codex/lifemate-autopilot`. Teammate có thể đọc code, sửa module, chạy test và mở PR trong khi P/R vẫn tiếp tục công việc hiện tại.

## Clone và tạo nhánh riêng

```bash
git clone --branch codex/lifemate-autopilot https://github.com/ntbaoheyhey/zaic-2026-lifemate.git
cd zaic-2026-lifemate
git switch -c codex/lifemate-ten-viec
python3.11 -m venv .venv
.venv/bin/python -m pip install -e . ruff
```

Thay `ten-viec` bằng tên mình và việc đang làm. Nhận một Issue hoặc thống nhất phạm vi module với nhóm trước khi sửa. Code P/R đã commit và push được tích hợp định kỳ; thay đổi đang làm trong worktree R sẽ lên nhánh chung sau khi R hoàn tất.

## Test trên máy mình

```bash
export LIFEMATE_DATA_ROOT='../train+public_test'
PYTHONPATH=src:scripts .venv/bin/python -m unittest discover -s tests
.venv/bin/ruff check .
.venv/bin/ruff format --check .
```

Đổi đường dẫn data cho đúng máy mình. Thư mục phải có `train/` và `public_test/`, gồm catalog và runtime BTC. Nếu chưa có kit, không đặt biến này; test cần data sẽ skip và phải ghi rõ khi mở PR. Không cần tải model để sửa code hoặc chạy test tổng hợp.

## Đọc gì trước khi sửa

1. Đọc [README](../README.md) để biết cấu hình và kết quả hiện tại.
2. Đọc [AGENTS](../AGENTS.md), rồi [HANDOFF P](../research/lifemate/HANDOFF.md) và [HANDOFF R](../research/lifemate/HANDOFF-train.md) để tránh làm trùng. AGENTS ở repo chính mô tả phiên P đang chạy của chủ repo; teammate chọn task riêng theo Issue đã nhận.
3. ASR bắt đầu ở `src/lifemate/asr.py`; agent ở `src/lifemate/native_agent.py`; runtime/submission ở `scripts/submission_runtime.py` và `notebooks/pipeline-01/`.
4. Tìm test tương ứng trong `tests/`, đọc provenance/journal trước khi thử lại hướng đã loại. LLM fast đã bị loại; soft deadline và FLA full152 còn chờ đánh giá.

## Chạy model khi cần

Mọi model run, train, merge adapter và conversion đều trên Kaggle T4×2 FP16 với đúng runtime đã ghim. Laptop chỉ dùng code/test/preflight/đóng gói và chấm prediction CPU nhẹ. [Notebook PIPELINE-01](../notebooks/pipeline-01/README.md) là điểm bắt đầu để tái chạy BEST; cần được cấp quyền xem dataset private và có data/model tương ứng trước khi Run all.

Mỗi người dùng tài khoản và token Kaggle của chính mình. Notebook/dataset giữ private, share quyền xem cho teammate hoặc group **Zalo AI Challenge 2026**. Code Git không chứa data, weights, Docker tar, prediction hoặc state trong `outputs/`; hỏi người phụ trách đúng tài nguyên cần dùng, không sao chép token hay claim của máy khác.

Claim theo [v7.2](../research/lifemate/codex-v7.2-accounts.md) chỉ khóa được các phiên trên cùng máy. Khi nhiều người làm cùng lúc, thống nhất account/job với nhóm trước mỗi run; không dùng chung account GPU đang bận. Không cần dừng phiên của người khác để phát triển code trên nhánh riêng.

Giữ nguyên split đã khóa và chỉ train/few-shot từ 1.081 mẫu train gốc. Muốn đo cùng baseline phải lấy manifest đúng hash từ người phụ trách, không tự tạo lại. P quản lý dev-B/validation và thay đổi BEST; teammate giao code, cấu hình, commit và kết quả có provenance qua PR. Không tuning theo public.

## Gửi thay đổi cho nhóm

```bash
git fetch origin
git merge origin/codex/lifemate-autopilot
# Chạy lại unittest và Ruff sau khi giải xung đột.
git add <cac-file-da-sua>
git commit -m "Mo ta thay doi"
git push -u origin HEAD
```

Trên GitHub, mở PR với base **`codex/lifemate-autopilot`**, ghi vấn đề, thay đổi, cách kiểm và hạn chế. Chỉ stage file đã review; không commit data/audio/weights/token, log thô, đường dẫn máy cá nhân hoặc file lớn. Không push trực tiếp lên nhánh tích hợp, force-push hay merge `main`.

Khi chỉ sửa code, không cần dán mega prompt P/R để khởi động một phiên điều phối khác. Hai prompt [P](../research/lifemate/codex-v8-P.md) và [R](../research/lifemate/codex-v8-R.md) là tài liệu tham khảo vai trò và kế hoạch hiện tại.
