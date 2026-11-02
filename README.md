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
| Controller | `baseline_agent.py`, `native_agent.py` | Qwen3.5-4B quyết định gọi tool nào. `baseline` là mặc định CLI, `native` là cấu hình C1 |
| Chuẩn hoá argument | `argument_normalization.py` | Ép argument theo schema của tool |
| Runtime và đánh giá | `pipeline.py`, `evaluate.py`, `run_io.py` | Chạy ToolEnv, ghi prediction/trace, chấm proxy |
| CLI | `cli.py` | Lệnh `lifemate split / infer / evaluate / transcribe / asr-evaluate` |

## Kết quả hiện tại (02/11/2026)

Điểm dưới đây là **proxy scorer trên train**, chạy trên transcript gold (chưa qua ASR), không phải điểm chính thức của BTC. Split: dev-A 152 mẫu để chọn cấu hình, dev-B 80 mẫu để xác nhận (đã dùng 2/6 lần), validation khoá (0/2).

| Run | dev-A gold | Quá giờ / P95 | Kết luận |
|---|---|---|---|
| E0 không làm gì | 7,24 | – | mốc dưới |
| G0 baseline | 16,22 | 12 / 30,03 s | mốc tham chiếu |
| **C1 = controller native** | **29,09** (+12,87, CI95 [7,19; 18,83]) | 9 / 30,02 s | **tốt nhất** |
| L1 tool spec rút gọn | 26,30 | 6 / 29,71 s | loại |
| E2n ask-continues | 29,09 (Δ0) | 8 | loại |
| E3n recheck-empty-done | 29,91 (+0,82, CI95 chạm 0) | 5 | loại, P2 đóng băng sau 3 lần loại liên tiếp |

**G1 (xác nhận trên dev-B): trượt vì độ trễ.** C1 đạt 31,50 so với baseline 24,52 (+6,98, vượt ngưỡng +5), nhưng số mẫu quá giờ tăng 2 → 4 và P95 tăng 27,89 → 29,40 s (ngưỡng 28,89 s). Vì vậy CLI vẫn giữ `--controller baseline` làm mặc định; C1 là phương án dự phòng đã đóng băng. Chi tiết: `research/lifemate/g1-decision-01.json`.

Điểm yếu đo được của C1: gần như không bao giờ hỏi lại đúng lúc (ask recall 0/21), nhóm app hiếm 22,8 điểm, prefill chiếm 65,7% thời gian.

Đang làm tiếp: G2 (audio thật trên dev-A, đã chạy xong control baseline), G3 (dữ liệu huấn luyện: ASR train 1.080 nguồn/3.516 audio đã xong, còn slot audit và export cuối), LoRA trên Qwen3.5-4B (trainer đã test trên CPU, chưa train thật), đo latency CUDA trên A30/Kaggle (bundle đã chuẩn bị, chưa chạy). Nhật ký đầy đủ ở `research/lifemate/HANDOFF.md` và `research/lifemate/experiments.jsonl`.

## Cách chạy nhanh

Cần Python 3.11, Mac Apple Silicon (MLX) hoặc GPU CUDA, và bộ kit dữ liệu đặt ngoài repo.

```bash
export LIFEMATE_DATA_ROOT=/đường/dẫn/train+public_test
python3.11 -m venv .venv-full
.venv-full/bin/python -m pip install -r requirements/mac-audio-tested.txt
.venv-full/bin/python -m pip install -e .
.venv-full/bin/lifemate split --output outputs/splits.json
.venv-full/bin/python scripts/download_mac_model.py --model qwen3.5-4b
.venv-full/bin/python scripts/download_mac_model.py --model qwen3-asr
```

Chạy audio → agent → chấm trên 50 mẫu dev (thêm `--controller native` để thử C1):

```bash
.venv-full/bin/lifemate infer --manifest outputs/splits.json --partition dev --limit 50 \
  --backend mlx --model models/qwen3.5-4b-4bit \
  --asr-backend mlx --asr-model models/qwen3-asr-0.6b-8bit \
  --output outputs/my-run.jsonl --timeout 30
.venv-full/bin/lifemate evaluate --manifest outputs/splits.json --partition dev --limit 50 \
  --predictions outputs/my-run.jsonl --traces outputs/my-run.traces.jsonl \
  --output outputs/my-run.metrics.json
```

Test và lint:

```bash
.venv-full/bin/python -m unittest discover -s tests
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

Trên CUDA dùng `pip install -e '.[cuda]'`, xem [docs/first-baseline.md](docs/first-baseline.md) và [docs/kaggle-latency.md](docs/kaggle-latency.md).

## Codex orchestrator (chạy thí nghiệm tự động)

Phần lớn thí nghiệm ở trên do một orchestrator chạy liên tục trên một máy Mac của nhóm. Mã nằm ở [`tools/codex-orchestrator/`](tools/codex-orchestrator/): một script Python chỉ dùng stdlib, mỗi vai (Planner, Worker, Verifier, Auditor) là một tiến trình `codex exec` mới, chạy lần lượt từng cái. Bộ nhớ nằm trên đĩa: `GOAL.md` (mục tiêu và luật), `queue.json` (danh sách task), `state.json`, `handoffs/`, `results/`. Codex không sửa queue trực tiếp; nó ghi file kết quả JSON và orchestrator kiểm tra rồi mới gộp vào.

Thư mục chạy thật là `.codex-orchestrator/` ở gốc repo. Thư mục này **không lên Git** (chứa log và trace), orchestrator tự thêm nó vào `.git/info/exclude`. `GOAL.snapshot-2026-11-02.md` là bản chụp mục tiêu lúc khởi tạo, chỉ để tham khảo.

```bash
cd tools/codex-orchestrator
export REPO=$(git rev-parse --show-toplevel)

# Khởi tạo lần đầu (tạo .codex-orchestrator/, nạp 16 task từ seed)
python3 orch-lifemate.py init --seed seed.json --goal GOAL.snapshot-2026-11-02.md

# Chạy nền trong tmux, tự dừng trước hạn freeze
tmux new -d -s lifemate "CODEX_FLAGS='--dangerously-bypass-approvals-and-sandbox' \
  STOP_AT=2026-11-16T00:00:00+07:00 python3 orch-lifemate.py run 2>&1 | tee -a \$REPO/.codex-orchestrator/orch.out"

# Xem trạng thái
python3 orch-lifemate.py status
tail -n 20 $REPO/.codex-orchestrator/logs/orchestrator.log

# Giao thêm việc (orchestrator đổi thành [>] và đưa vào queue với ưu tiên P0)
echo "- [ ] việc cần làm thêm" >> $REPO/.codex-orchestrator/inbox.md

# Dừng an toàn sau bước hiện tại; chạy tiếp thì xoá STOP rồi chạy lại lệnh tmux
touch $REPO/.codex-orchestrator/STOP
# Khẩn cấp: pkill -f orch-lifemate.py
```

`--dangerously-bypass-approvals-and-sandbox` cho Codex toàn quyền trên máy, chỉ dùng trên máy riêng. Mặc định script dùng `-s workspace-write`. Kiểm thử orchestrator bằng Codex giả: `bash test/run-tests.sh` (30 kiểm tra).

Trạng thái lúc 02/11/2026 23:30: **đang dừng** (đã đặt STOP), 43 lượt chạy, task T017 (dedup dữ liệu G3) dừng giữa chừng sẽ được thử lại khi chạy tiếp.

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
