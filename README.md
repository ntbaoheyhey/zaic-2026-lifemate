# Zalo AI Challenge 2026 — LifeMate

**Teammate bắt đầu tại [hướng dẫn cùng phát triển](docs/COLLABORATION.md).** Code tích hợp hiện nằm trên nhánh `codex/lifemate-autopilot`; mỗi người tạo nhánh riêng và mở PR vào nhánh này.

Repository private của nhóm dùng để phát triển giải pháp ASR tiếng Việt → LLM tool-call → thực thi ToolEnv của BTC → submission. Cập nhật ngày 04/11/2026.

## Trạng thái v8

BEST là **C1+L3+E5+L5+ASR2 FP16 + Qwen3.5-4B gốc**. Control trên Kaggle T4×2 đạt **22,730263** trên 152 mẫu dev-A audio, có **10 timeout/152**. PIPELINE-01 đã tạo đủ 634 dòng submission và được người dùng báo điểm public **22,59**. Public chỉ dùng ghi nhận kết quả, không dùng để tuning.

PIPELINE-01 **chưa qua cổng timeout ≤3/152**. Docker và smoke5 đã hoàn tất; A30 chưa được kiểm. Adapter LLM fast bị loại do giảm chất lượng. Cờ `--soft-deadline-seconds` mặc định tắt. FLA riêng, soft24 và tổ hợp FLA+soft27,5 đều đã bị loại sau đánh giá đủ152 mẫu; BEST không đổi. Xem [kết quả so cặp](research/lifemate/v8-p-latency-results.md).

Phiên P phụ trách pipeline, đánh giá và submission; phiên R nghiên cứu, train và giao ứng viên. Xem [bộ nhớ làm việc của P](research/lifemate/P-NOW.md), [HANDOFF của R](research/lifemate/HANDOFF-train.md), [prompt P](research/lifemate/codex-v8.1-P.md) và [prompt R](research/lifemate/codex-v8-R.md). Các số Mac/v4 trong tài liệu cũ là lịch sử.

## Bản đồ code

| Thành phần | Điểm bắt đầu |
|---|---|
| ASR | `src/lifemate/asr.py`, `scripts/asr_cuda_eval.py` |
| LLM và tool loop | `src/lifemate/native_agent.py`, `src/lifemate/argument_normalization.py` |
| Runtime, watchdog, chấm điểm | `src/lifemate/pipeline.py`, `src/lifemate/evaluate.py`, `scripts/submission_runtime.py` |
| Notebook và submission | [PIPELINE-01](notebooks/pipeline-01/README.md), [định dạng submission](docs/submission-format.md) |
| Kiểm thử | `tests/`, `.github/workflows/checks.yml` |
| Model và runtime được ghim | `configs/models.json`, `kaggle/`, `requirements/` |

## Cài môi trường phát triển

Python 3.11 đủ cho code và unit test CPU. Mọi lượt chạy model, train, merge adapter và conversion đều chạy trên Kaggle.

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -e . ruff
export LIFEMATE_DATA_ROOT='../train+public_test'
PYTHONPATH=src:scripts .venv/bin/python -m unittest discover -s tests
.venv/bin/ruff check .
.venv/bin/ruff format --check .
```

Đổi `LIFEMATE_DATA_ROOT` theo vị trí bộ kit BTC trên máy mình. Nếu chưa có data, bỏ dòng `export`: các test cần kit sẽ skip, chưa được tính là full gate. Code và test tổng hợp có thể phát triển độc lập với weights.

Notebook Kaggle dùng runtime đã ghim riêng; không lấy môi trường CPU này làm môi trường đánh giá. Đọc [PIPELINE-01](notebooks/pipeline-01/README.md) và thống nhất tài khoản/dataset với người phụ trách trước khi chạy GPU.

## Cộng tác và ràng buộc

- Nhận một việc trong [Issues](https://github.com/ntbaoheyhey/zaic-2026-lifemate/issues), tạo nhánh `codex/lifemate-<ten>-<viec>`, rồi mở PR vào `codex/lifemate-autopilot` theo [CONTRIBUTING](CONTRIBUTING.md).
- Laptop dùng cho code, test, preflight và đóng gói. Mọi model run dùng Kaggle; mỗi account chỉ có một GPU job. Claims local không đồng bộ giữa hai máy, nên cần thống nhất account/job trước khi chạy.
- Data BTC, audio, weights, prediction, token và state vận hành ở ngoài Git. Chỉ người có quyền mới chia sẻ tài nguyên private; mỗi teammate dùng token Kaggle riêng.
- Train/few-shot chỉ dùng partition train gốc 1.081 mẫu. Không tạo lại split, không train trên dev/public. Dev-B đã dùng 2/6, validation 0/2 do P quản lý.
- LLM <5B, tổng model <6B; context ≤16.384 token; watchdog cứng 30 giây gồm ASR; inference offline và một ToolEnv/mẫu.

Đối chiếu luật mới nhất ở [portal BTC](https://challenge.zalo.ai/portal/lifemate). [Journal](research/lifemate/experiments.jsonl) và [báo cáo nghiên cứu](research/lifemate/autopilot-report.md) lưu bằng chứng cùng giới hạn của từng kết quả.
