Đây là lệnh RESUME trong Codex CLI cho dự án LifeMate. Người dùng đã dừng chat trong Codex app để chuyển sang CLI; trạng thái paused hiện tại là checkpoint chuyển phiên, không phải yêu cầu tiếp tục chờ. Sau khi đọc và kiểm tra trạng thái, chuyển sang running bằng scripts/autopilot_state.py và tiếp tục trực tiếp trong phiên CLI này.

Workspace: /Users/bao/Documents/ChatGPT/zaic
Branch: codex/lifemate-autopilot
Draft PR duy nhất: #6 vào codex/lifemate-baseline

Trước mọi thao tác, đọc theo thứ tự:
1. research/lifemate/HANDOFF.md
2. outputs/autopilot-state.json
3. AGENTS.md
4. research/lifemate/codex-mega-prompt-v3.md (toàn bộ)
Chỉ đọc phần v2.1 còn được v3 viện dẫn khi cần. V3 là chỉ thị hiện hành, thay các điểm mâu thuẫn của v2.1. Kiểm PID, command và start time của job nền trước khi chạy gì; không chỉ kiểm PID tồn tại. Không khởi chạy một phiên Codex khác, helper hay subagent.

Tình trạng bàn giao đã xác minh lúc dừng:
- Không có model job đang chạy. Không có inference/ASR/training mới trong phiên vừa rồi.
- A0 đã hoàn tất, commit b034b00 đã push. Prompt v3, AGENTS, legacy/v3 gates, re-gate, journal và PR #6 đã cập nhật.
- C1 native E1 là best: dev-A gold 29.0883458647/100, delta so baseline +12.8712406015, CI95 [7.1925516917,18.8347431078], timeout9 so12, P95 30.0214 so30.0255s. G1-pre qua; chỉ G0 là gate đã qua. CLI vẫn default baseline đến G1.
- Dev-B 1/6, validation 0/2. P2 v3 mới0/10, latency run0/4. Không chạy lại E1/E2/E3 baseline cũ.
- Automation30phút đã PAUSED qua tool; không bật lại, không tạo automation/heartbeat/lịch checkpoint mới, không tạo backup theo giờ. Bỏ qua delivery cũ nếu còn.

Công việc đang dở nằm NGAY TRONG WORKTREE, chưa commit, phải bảo toàn:
- src/lifemate/native_agent.py, pipeline.py, cli.py và tests/test_native_agent.py: flag --compact-tool-spec mặc định OFF, native-only; chỉ bỏ description/title/examples/$comment trong schema, giữ top-level tool description, tên property, required/enum/x-ref/x-match và constraints. SYSTEM không đổi. Cần review kỹ và hoàn tất kiểm thử CLI/pipeline trước dùng.
- scripts/latency_breakdown.py và tests/test_latency_breakdown.py: dedup telemetry theo model step, lưu per-sample details trong outputs; tool time/overhead riêng và prompt của lượt timeout chưa được telemetry ghi thì phải báo unknown.
- research/lifemate/latency-breakdown-01.json và l1-token-audit-01.json là aggregate CPU audit mới; outputs/latency-breakdown-01.details.json là chi tiết gitignored, không commit.
- Số đo: native prefill65.706% tổng elapsed; truncation4/466=0.858% nên E4n chưa đủ điều kiện >3%; baseline E2 ask_continued24/152. L1 giảm prompt trung bình5231.01→4274.66 token (-18.282%); SYSTEM376 token. Đây chưa phải bằng chứng model quality hay latency improvement.
- 148 unittest đã PASS với LIFEMATE_DATA_ROOT, không skip. Ruff còn đúng2 lỗi ở lần kiểm gần nhất: I001 import order trong native_agent.py; RUF100 unused noqa:E402 ở tests/test_latency_breakdown.py. Dừng trước khi sửa vì user yêu cầu. Không commit code lỗi. Log /tmp/lifemate-l1-tests.log có thể còn.

Việc đầu tiên khi resume:
1. Kiểm worktree và job; không git reset/clean, không overwrite outputs hoặc chạy pull đè WIP.
2. Review và hoàn thiện WIP, sửa2 lỗi Ruff, bổ sung provenance cần thiết của token audit (model/tokenizer revision, source/data hashes), kiểm flag hoạt động xuyên CLI→pipeline→native và default không đổi.
3. Chạy LIFEMATE_DATA_ROOT='/Users/bao/Downloads/train+public_test' .venv-full/bin/python -m unittest discover -s tests; .venv/bin/ruff check .; .venv/bin/ruff format --check .
4. Cập nhật atomic state/HANDOFF (<=150 dòng), journal aggregate rồi commit bước đã hoàn tất. L-analysis đã có output: cập nhật queue, không chạy ghi đè.
5. Theo v3 track L: L1 được số đo prefill/token audit hỗ trợ. Ghi hypothesis/config/control C1/provenance; smoke10 chỉ bắt crash, rồi full152 dev-A gold bằng detach_job.py/launch_job.py, --resume, output mới. Chấm và paired bootstrap1000 với C1, check_gates gate latency theo v3, ghi quyết định. Sau đó E2n/E3n trên best native theo queue/lịch/plateau.

Tiếp tục toàn bộ chương trình v3 tới mục10 hoặc freeze16/11/2026, hoàn thành sớm nếu có thể; không chỉ đưa kế hoạch rồi kết thúc. Không cần hỏi duyệt ở checkpoint. Giữ lịch VN và khi tới hạn freeze best để sang bước sau; không đánh dấu gate chưa đủ bằng chứng là passed. Không helpers/subagents. Chỉ1 model job/Mac; CPU-only work được làm trong lúc model chạy, nhưng không sửa source/provenance mà job đang dùng.

Giữ mọi luật dữ liệu/contest trong AGENTS và v3: train-only cho training/few-shot; không labels/final_state/hidden environment vào agent; một ToolEnv/mẫu; không external inference API; splits.json bất biến; models chỉ trong configs/models.json, budget tensor<5B/<6B; reserve held-out trước chạy. V3§7.3 cho G1 baseline/candidate pair một dev-B use, cần hỗ trợ reservation có test trước dùng; không giảm historical counters. Validation khóa tới G5 và tối đa2 lần audio.

Không chi tiền, thêm model/dataset, merge baseline/main hay force-push. Việc vượt giới hạn thì bỏ qua/ghi lý do và tiếp tục việc được phép. Không credential Kaggle thì chuẩn bị artifact/hướng dẫn đầy đủ, không dừng chờ. Giữ các kết quả âm và outputs cũ. Lưu HANDOFF+state sau mỗi bước, trước compaction; chỉ native/documented compaction, không app-server khác hay sửa history. Nếu user nhắn dừng/pause, lưu handoff rồi dừng.

Ưu tiên tiến độ trong HANDOFF/journal/PR thay vì chat dài. Chỉ báo ngắn khi cần theo yêu cầu giao diện, khi người dùng hỏi, hoặc khi hoàn tất. Bắt đầu kiểm tra và thực hiện ngay.
