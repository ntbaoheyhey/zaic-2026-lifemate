# LifeMate — RESUME sau lần tạm dừng 02/11/2026

Chỉ thực hiện prompt này khi người dùng trực tiếp yêu cầu RESUME/tiếp tục hoặc gửi lệnh đọc và thực hiện file này. Việc tạo/lưu file không tự hủy trạng thái PAUSED.

Đây là lệnh RESUME: tiếp tục làm việc ngay trong chính phiên đang nhận lệnh. Không chỉ đưa kế hoạch rồi dừng. Không gọi helper, subagent, phiên Codex/AI khác hoặc dịch vụ inference ngoài. Không chạy AI/model trên Kaggle trong phạm vi lệnh này; chỉ chuẩn bị artifact và hướng dẫn offline.

## Workspace và nguồn chỉ thị

- Workspace: `/Users/bao/Documents/ChatGPT/zaic`.
- Branch: `codex/lifemate-autopilot`.
- Draft PR duy nhất: #6 vào `codex/lifemate-baseline`; không merge.
- Dataset: `/Users/bao/Downloads/train+public_test`.
- Trước mọi thao tác triển khai, đọc theo thứ tự:
  1. `research/lifemate/HANDOFF.md`.
  2. `outputs/autopilot-state.json`.
  3. `AGENTS.md`.
  4. Toàn bộ `research/lifemate/codex-mega-prompt-v3.md`.
- V3 là chỉ thị hiện hành; chỉ đọc phần v2.1 còn được viện dẫn khi cần. Ràng buộc người dùng mới nhất được ưu tiên.
- So sánh checkpoint dưới đây với trạng thái thật; không dùng thông tin cũ để ghi đè tiến độ mới hơn.

## Checkpoint đã lưu

PAUSED theo user lúc 02/11/2026 14:10:36 giờ Việt Nam. Không còn job model được ghi nhận đang chạy.

L1 `--compact-tool-spec` đã hoàn tất, KHÔNG chạy lại:
- Run: `L1-compact-spec-dev-A-gold-01`.
- Supervisor exit 0 lúc 14:07:11 VN; elapsed 2119.896 giây.
- 152/152 mẫu, 6 timeout, 0 execution error.
- Output: `outputs/l1-compact-spec-dev-a-gold-01.jsonl`.
- Metadata/trace: cùng prefix `.run.json`, `.traces.jsonl`.
- Log: `outputs/logs/l1-compact-spec-dev-a-gold-01-worker.log`.
- Chưa evaluate, diagnose, bootstrap, check_gates hoặc quyết định giữ/bỏ. Sáu timeout chưa đủ chứng minh L1 tốt hơn; phải kiểm điểm và CI.
- Smoke L1 đã xong trước đó; không chạy lại smoke hoặc inference L1 đã hoàn tất.

Best vẫn là C1 = native E1, Qwen3.5-4B MLX4bit, flags OFF:
- Dev-A gold 29.0883458647/100; 9 timeout; P95 30.0214 giây.
- Control: `outputs/e1-native-dev-a-gold-01.jsonl` và `.metrics.json`.
- So G0 baseline: +12.8712406015 điểm, CI95 [7.1925516917, 18.8347431078].
- Chỉ G0 đã qua; G1-pre đủ điều kiện nhưng G1 chưa qua. CLI vẫn mặc định baseline đến G1.
- Dev-B 1/6, validation 0/2. P2 v3 mới 1/10; latency 1/4; consecutive discards 0.

## Code chưa commit — phải bảo toàn

- `scripts/build_trajectories.py`: thêm tham số `compact_tool_spec=False` cho renderer, native-only; giữ mặc định cũ.
- `scripts/build_asr_trajectories.py`: tạo biến thể train ASR từ replay gold đã audit; không tạo model/ToolEnv mới. Kiểm checkpoint ASR hoàn chỉnh, partition/data/audio/model hashes; thay mọi lượt user bằng ASR; giữ nguyên target và observations; lọc slot thiếu; không dùng gold để sửa transcript.
- `tests/test_asr_trajectories.py`: 4 test tổng hợp cho thay toàn bộ user turns, giữ observations, slot mất/missing transcript, input/target leakage và compact renderer.
- `research/lifemate/HANDOFF.md` cũng có thay đổi chưa commit để ghi PAUSED.
- Kiểm gần nhất: 173 unittest PASS, không skip; Ruff lint và format đều PASS. Chưa chạy ASR train hoặc export biến thể thực. WIP cần review/provenance/journal trước commit.
- Không sửa `src/lifemate` trong lúc L1 chạy; source L1 đã được kiểm không đổi.
- Không `git reset`, `git clean`, stash mất dấu WIP, checkout đè file, pull đè code hoặc overwrite output.

## Việc đã hoàn tất và push

HEAD đã push tại checkpoint: `78f68ed` — chuẩn bị bundle CUDA riêng tư, không chạy remote.
- `scripts/prepare_cuda_latency.py`, `scripts/cuda_latency.py`, `tests/test_cuda_latency.py`.
- `docs/kaggle-latency.md`, `research/lifemate/cuda-latency-preparation-01.json`.
- Bundle local `outputs/cuda-latency-c1-02`: 224 file đã verify, 152 dev-A gold; không dev-B/validation/label/final_state. Initial states riêng cho ToolEnv; không đưa vào agent.
- HF base revisions/licence/ngày phát hành đã kiểm bằng metadata; không thêm model.
- Chưa đo CUDA, hard watchdog hoặc CUDA audio; G5 chưa có evidence. Rebuild bundle theo cấu hình cuối nếu best đổi. Không upload dữ liệu.

P4 đã có partition 1026 train + 54 train-heldout, replay gold 1080 nguồn/2472 calls, loader completion-only và exclusive-end loss có test, gold leakage audit qua.
- Manifest: `outputs/p4-training-partition-01/manifest.json`.
- Replay/export: `outputs/p4-gold-trajectories-01`.
- Audit: `research/lifemate/p4-gold-export-audit-01.json`.
- Train ASR còn planned; source renderer vừa đổi nên kiểm provenance hiện tại trước lần chạy đầu. G3 chưa qua.

## Thứ tự thực hiện khi RESUME

1. Kiểm nhánh, worktree và job thật. Với job được ghi nhận, đối chiếu PID + command + start time; không chỉ kiểm PID tồn tại. Không launch trùng. Sau khi kiểm tra, dùng `scripts/autopilot_state.py`/`update_state` chuyển `status=running`, `user_paused=false`, ghi `resumed_at`; giữ nguyên lịch sử và counters.
2. Review/hoàn thiện WIP ASR augmentation. Không coi test tổng hợp là bằng chứng model quality hoặc G3. Trước code commit chạy đủ:

   ```sh
   LIFEMATE_DATA_ROOT='/Users/bao/Downloads/train+public_test' .venv-full/bin/python -m unittest discover -s tests
   .venv/bin/ruff check .
   .venv/bin/ruff format --check .
   ```

   Lưu report aggregate, append journal, atomic state/HANDOFF rồi commit bước hoàn tất. Không commit code lỗi.
3. Chấm L1 output hiện có bằng CLI `evaluate` trên đúng 152 dev-A trong `outputs/dev-ab.json`; dùng traces để timeout/lỗi được tính đúng. Chạy `scripts/diagnose_runs.py` với metrics C1 và L1, paired bootstrap 1000; chạy `scripts/check_gates.py --gate latency` theo v3. Giữ chi tiết trong `outputs/`; chỉ aggregate đưa vào research/journal. Nếu metrics/report đã tồn tại ở phiên sau, kiểm provenance rồi tái sử dụng, không ghi đè hay chạy model lại.
4. Quyết định giữ/bỏ đúng v3: guard tương đối timeout <= control, P95 <= control+1s, empty không giảm quá 2 mẫu; tiêu chí gain hoặc nhánh latency có CI lower > -1 và timeout giảm >=3 hoặc P95 giảm >=2s. Không promote chỉ từ token audit/số timeout. Cập nhật best, plateau, queue, journal, HANDOFF và commit.
5. Tiếp E2n `--ask-continues`, rồi E3n `--recheck-empty-done` trên best native sau L1. Mỗi vòng chỉ đổi một yếu tố, smoke10 bắt crash, rồi full152 gold, provenance cố định, output mới, `--resume`; dùng `detach_job.py`/`launch_job.py`. Không chạy lại E2/E3 baseline cũ. Commands/conditions nằm trong state queue; khóa lại đúng best flags trước launch.
6. Trong lúc một job model chạy, làm CPU-only P4/audit/Kaggle prep và báo cáo; không sửa source/provenance job đang dùng. ASR và training cũng là job model, không chạy đồng thời trên Mac. Train ASR dùng queue `P4-train-ASR-01`, rồi slot audit/ASR export/final leakage audit và render theo best sau G1.
7. Tiếp toàn bộ chương trình v3 tới mục10 hoặc freeze16/11/2026, hoàn thành sớm nếu được. Tính lịch theo ngày VN thực tế; tới hạn đóng băng best và chuyển bước. Không đánh dấu cổng thiếu bằng chứng là passed. Sau15/11 23:59 không đổi model/controller. Không dừng ở checkpoint để xin duyệt.

## Ràng buộc giữ nguyên

- Chỉ làm trực tiếp trong phiên này; không helpers/subagents/AI ngoài phiên, không external inference API. Local model inference/ASR/training của dự án được phép khi RESUME, theo queue và chỉ1 job model/Mac.
- Không chi tiền, thêm model/dataset ngoài allowlist, merge baseline/main hoặc force-push. Vượt giới hạn thì ghi lý do/bỏ qua và tiếp tục việc được phép.
- Training/few-shot/trajectories chỉ từ train gốc. Agent không nhận label/final_state/hidden environment. Một ToolEnv mỗi mẫu inference, giữ mọi actual calls.
- `outputs/splits.json` bất biến; SHA256 `5ebddbe4a99ba835766e06f1e033cc9df36d14ed19624f409bd2d8af9b96cfa4`.
- Models theo `configs/models.json`; LLM<5B, tổng inference<6B; kiểm declared và tensor thật.
- Dev-B tối đa6; reserve trước chạy. G1 baseline/candidate pair tính1 use theo v3§7.3, journal từng run, không giảm historical counters. Pair reservation đã có code/test.
- Validation khóa tới P7/G5 đủ điều kiện; tối đa2 ứng viên, mỗi ứng viên một lần audio; không tune sau khi xem.
- Automation30phút đã PAUSED; không bật lại, không tạo automation/heartbeat/checkpoint schedule hoặc backup theo giờ. Bỏ qua delivery cũ.
- HANDOFF<=150 dòng, lưu sau mỗi bước và trước compaction; state atomic. Chỉ compaction native/documented, không mở app-server khác hay sửa history. Không coi lưu file là đã compact.
- Log chỉ tail5/aggregate; diagnostic stdout<=40 dòng; không dump raw transcript/trace. Data/audio/weights/outputs thô giữ gitignored.
- Bảo toàn kết quả âm và output cũ. Không suy CUDA/A30 speed từ M3. Không tuyên bố chất lượng từ unit tests/replay/smoke.
- Nếu user nhắn dừng/pause: lưu state/HANDOFF, dừng công việc, không tự resume.

Bắt đầu kiểm tra và thực hiện ngay khi người dùng gửi lệnh RESUME này.
