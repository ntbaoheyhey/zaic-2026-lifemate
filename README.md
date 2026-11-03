# Zalo AI Challenge 2026 — LifeMate

Repository private của nhóm 3 người, dùng để phát triển giải pháp và trao đổi công việc. Cập nhật ban đầu: 01/11/2026.

**Hướng giải:** ASR tiếng Việt → LLM hiểu context/history → thực thi tool qua runtime BTC → xuất tool calls và state hash.

## Bắt đầu ở đây

- [Discussions — trao đổi chung, câu hỏi, quyết định kỹ thuật](https://github.com/ntbaoheyhey/zaic-2026-lifemate/discussions).
- [Issues — nhận việc, báo lỗi, theo dõi thí nghiệm](https://github.com/ntbaoheyhey/zaic-2026-lifemate/issues).
- [Cài đặt local và kiểm tra dữ liệu](docs/setup.md).
- **[Chạy baseline đầu tiên](docs/first-baseline.md)** và [chia việc cho ba thành viên](docs/team-first-week.md).
- **[Chạy pipeline audio → agent → kết quả](docs/audio-pipeline.md)**, gồm ASR history và đo thời gian toàn mẫu.
- [Kết quả đầy đủ 50 dev, gồm ASR và giới hạn](docs/audio-benchmark-2026-11-01.md).
- [Đối chứng controller: giữ bản audio cũ, các bản batch là thử nghiệm](docs/controller-benchmark-2026-11-01.md).
- [Cách nhóm phối hợp](CONTRIBUTING.md) và [roadmap](docs/roadmap.md).
- [Báo cáo nghiên cứu LifeMate](research/LIFEMATE_RESEARCH_2026-11-01.md).

## LifeMate là gì

LifeMate là bài thi trợ lý giọng nói của Zalo AI Challenge 2026. Mỗi mẫu gồm audio yêu cầu của người dùng (có thể kèm lịch sử hội thoại) và một ToolEnv mô phỏng các app trên thiết bị. Hệ thống phải nghe audio, hiểu ý định, gọi đúng chuỗi tool trên runtime BTC rồi xuất tool calls và state hash. Chấm theo kết quả thực thi, trong giới hạn 30 giây/mẫu.

Pipeline của nhóm nằm trong `src/lifemate/`:

| Thành phần | File | Vai trò |
|---|---|---|
| ASR | `asr.py` | Qwen3-ASR 0.6B (MLX 8-bit trên Mac) chuyển audio và history thành text |
| Controller | `baseline_agent.py`, `native_agent.py` | Qwen3.5-4B quyết định gọi tool nào. `native` là mặc định CLI; baseline vẫn chọn được bằng flag |
| Chuẩn hoá argument | `argument_normalization.py` | Ép argument theo schema của tool |
| Runtime và đánh giá | `pipeline.py`, `evaluate.py`, `run_io.py` | Chạy ToolEnv, ghi prediction/trace, chấm proxy |
| CLI | `cli.py` | Lệnh `lifemate split / infer / evaluate / transcribe / asr-evaluate` |

## Kết quả hiện tại — v4 (03/11/2026)

Các điểm là proxy nội bộ, không phải leaderboard. Dev-A có 152 ID cố định;
dev-B đã dùng 2/6, validation 0/2 còn khóa tới khi có số CUDA.

| Cấu hình | Gold /100 | Audio /100 | Quyết định |
|---|---:|---:|---|
| G0 baseline | 16,2171 | 7,7193 | Control |
| C1 native | 29,0883 | 14,0989 | Promote theo v4 |
| C1+L3 | 29,5160 | 14,4278 | Control của E5 |
| C1+L4 | 29,3515 | Chưa đo | Discard, không cải thiện latency |
| C1+L3+E9 | 26,7251 | Chưa đo | Discard: điểm giảm, timeout 6→13 |
| C1+L3+E10 | 29,5160 | Chưa đo | Discard: delta 0, CI [0;0] |
| **C1+L3+E5** | **31,8118** | **14,4424** | **Best gold; G2 vẫn fail timeout** |
| E6 Qwen3-4B cùng L3+E5 | 27,8305 | Chưa đo | Discard: điểm giảm, timeout 5→10 |

G1 v3 trượt latency vẫn được giữ trong lịch sử; v4 chọn theo điểm và guard timeout,
coi P95 M3 là cảnh báo. G2 của C1+L3 vẫn trượt: audio hơn baseline 6,71 điểm nhưng
8 timeout so với 4, vượt guard +3. Audio/gold 48,88%. Chưa có CUDA hoặc validation.
CLI mặc định native với flag tùy chọn tắt; best hiện dùng `--block-repeated-calls` cùng bank E5 được ghi trong HANDOFF.

G3 đã qua với 3.389 train +162 loss-heldout. LoRA BF16 và 4-bit trên Mac đều lỗi
Metal trước bước optimizer đầu tiên; các job CUDA đã chuẩn bị nhưng chưa chạy.
E5 few-shot được giữ theo v4 delta ≥2 dù CI còn cắt qua 0: bank-v4-02 có 530 trajectory train-only,
chọn 2–3 ví dụ, thêm tối đa 2.048 token. Native controller nay hiểu cả XML của
Qwen3.5 và JSON của Qwen3-Instruct; E6 đã chạy và bị loại. Docker E5 đã build/kiểm CPU/meta, chưa forward CUDA; xem [deployment](docs/deployment.md).

Xem [báo cáo v4](research/lifemate/autopilot-report.md), [HANDOFF](research/lifemate/HANDOFF.md),
[journal](research/lifemate/experiments.jsonl) và [checklist nộp bài](docs/submission-checklist.md).
Các job private cho acc1/acc2/acc3/acc5 nằm trong [phân công Kaggle](kaggle/ACCOUNTS.md).

## Cách chạy nhanh

Cần Python 3.11, Mac Apple Silicon (MLX) hoặc GPU CUDA, và bộ kit dữ liệu đặt ngoài repo.

```bash
export LIFEMATE_DATA_ROOT='../train+public_test'
python3.11 -m venv .venv-full
.venv-full/bin/python -m pip install -r requirements/mac-audio-tested.txt
.venv-full/bin/python -m pip install -e .
.venv-full/bin/python scripts/download_mac_model.py --model qwen3.5-4b
.venv-full/bin/python scripts/download_mac_model.py --model qwen3-asr
```

Dùng lại split đã khóa ở outputs/splits.json và outputs/dev-ab.json; không tạo lại split.
Ví dụ chạy audio trên dev-A với C1+L3 (chỉ chạy khi model slot trống, dùng output mới):

```bash
.venv-full/bin/lifemate infer --manifest outputs/dev-ab.json --partition dev-A \
  --backend mlx --model models/qwen3.5-4b-4bit --block-repeated-calls \
  --asr-backend mlx --asr-model models/qwen3-asr-0.6b-8bit \
  --output outputs/my-run.jsonl --timeout 30
.venv-full/bin/lifemate evaluate --manifest outputs/dev-ab.json --partition dev-A \
  --predictions outputs/my-run.jsonl --traces outputs/my-run.traces.jsonl \
  --output outputs/my-run.metrics.json
```

Test và lint:

```bash
.venv-full/bin/python -m unittest discover -s tests
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

Trên CUDA dùng `pip install -e '.[cuda]'`, xem [docs/first-baseline.md](docs/first-baseline.md) và [docs/kaggle-latency.md](docs/kaggle-latency.md).

## Quy trình phát triển hiện tại

Nguồn chỉ thị là [prompt v4](research/lifemate/codex-mega-prompt-v4.md) và AGENTS.md.
Làm trực tiếp trong một chat, một job model trên Mac; đọc HANDOFF/state và kiểm
PID, command, start time trước khi chạy. Không dùng helper/subagent hoặc khởi
orchestrator cũ. Các thư mục điều phối trước đây chỉ giữ nguyên làm lịch sử.
Sau mỗi job hoàn tất: chấm, quyết định, một dòng journal, cập nhật state/HANDOFF,
test + Ruff trước code commit và push lên codex/lifemate-autopilot; không merge.

E5 chỉ bật bằng `--fewshot-bank outputs/e5-fewshot-bank-v4-02 --fewshot-token-budget 2048`.
Bank và original-train membership được kiểm hash trước model load; bank-01 không dùng.
Đây là flag thí nghiệm, không phải cấu hình mặc định hay bằng chứng tăng điểm.

## Ràng buộc thiết kế

| Hạng mục | Giới hạn LifeMate |
|---|---|
| Tổng model | Dưới 6B tham số |
| Riêng LLM | Dưới 5B |
| Context | Tối đa 16.384 token |
| Inference | Offline, tối đa 30 giây/mẫu |
| Máy chấm | 1 NVIDIA A30, CPU 16 core, RAM 64 GB |
| Môi trường | Một ToolEnv/mẫu; nộp mọi call; không đọc trực tiếp file state |

Luật có thể cập nhật; luôn đối chiếu [portal chính thức](https://challenge.zalo.ai/portal/lifemate) và Docker guideline BTC.

## Các mốc chính — giờ Việt Nam

- **16/11/2026 23:59:** nộp và đóng băng giải pháp.
- **20/11/2026 09:00:** nhận private test.
- **23/11/2026 23:59:** nộp kết quả private bằng giải pháp đã đóng băng.

## Dữ liệu và tài nguyên

Mỗi thành viên đặt bộ kit ngoài Git và khai báo `LIFEMATE_DATA_ROOT` trên máy mình. `.gitignore` loại dữ liệu thi, audio, runtime BTC, model weights, prediction và secrets. Không dùng `git add -f` để đưa các file này vào repo; không dán dữ liệu cá nhân hoặc raw state vào Issues/Discussions.

Tài nguyên phát triển dự kiến: Mac M3 Pro 36 GB và Kaggle Free của các thành viên. Không áp dụng ngân sách/metric của DataMate cho LifeMate.
