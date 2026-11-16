# HANDOFF — cập nhật 2026-11-02T08:31:47+07:00, native source 23a7884; run commit 6952eea
## Giai đoạn và cổng hiện tại
G0 đã qua; P1 xong; P2 iteration1 E1 native, full dev-A gold đang chạy.
Nhánh codex/lifemate-autopilot; draft PR #6 vào codex/lifemate-baseline, chưa merge.
Repo /Users/bao/Documents/ChatGPT/zaic; dataset /Users/bao/Downloads/train+public_test.
## Cấu hình tốt nhất hiện tại
baseline, flags tắt, Qwen3.5-4B MLX4bit + Qwen3-ASR-0.6B8bit; chưa fine-tune.
Control dev-A gold16.2171052632/100 proxy,12 timeout,P95=30.0255s; audio chưa đo.
Control outputs/p0-control-dev-a-gold-01.metrics.json; noop7.2368421053/100.
Native chưa có điểm full152; không dùng smoke/parity/replay làm bằng chứng tăng điểm.
## Job đang chạy
E1-native-dev-A-gold-01: supervisor PID85768, worker PID85777; active=True.
Snapshot 2026-11-02T08:30:56+07:00: 143/152, ETA khoảng134s.
Log outputs/logs/e1-native-dev-a-gold-01-worker.log; output outputs/e1-native-dev-a-gold-01.jsonl; command/identity trong state.
Checkpoint định kỳ: 143/152, timeout8, execution_error0; PID identity khớp.
Không sửa src/lifemate hoặc chạy model khác khi job model đang hoạt động.
## Bước vừa xong
E1 native: tools=, history tool_calls/role tool, parser function=/parameter= theo template đã kiểm.
Giữ quy tắc control, no-Markdown/no-explanation; baseline CLI default không đổi.
Smoke-02 đủ10/10 không timeout/execution error. Smoke-01 superseded, không chấm score.
Native parity-01 qua36/36 outputs, predictions identical,29 cache-hit events,0 invalid.
Report research/lifemate/e1-native-parity-01.json; diagnostic120s không phải timing gate30s.
P4 metadata dedup: loại1 gần trùng;1026 train+54 train-heldout (5% nhóm transcript).
Gold trajectory:1080 mẫu,2472 actual calls;77 empty,108 ask_plus_action.
Mỗi renderer có3370 train+182 train-heldout steps; parser roundtrip7104/7104 qua.
Native train P95=8087;137 train+24 heldout steps >8192 cần lọc trước P5.
P4 reports research/lifemate/p4-training-partition-01.json và p4-gold-trajectories-01.json.
Raw data outputs/p4-gold-trajectories-01; chưa ASR augmentation, G3 chưa qua.
105 tests qua không skip với LIFEMATE_DATA_ROOT; Ruff lint/format toàn repo sạch.
Format2 script research cũ giữ AST ngoài thứ tự import, không chạy lại audit dataset cũ.
## Bước tiếp theo
Chờ E1-native-dev-A-gold-01 đủ152; job đã launch qua detach/supervisor, không chạy trùng.
infer --root /Users/bao/Downloads/train+public_test --manifest outputs/dev-ab.json --partition dev-A
--controller native --backend mlx --model models/qwen3.5-4b-4bit --timeout 30 --max-tokens 256.
Sau run đủ152: evaluate -> outputs/e1-native-dev-a-gold-01.metrics.json.
diagnose_runs --runs control.metrics.json candidate.metrics.json -> outputs/e1-native-vs-control-01.json.
check_gates iteration, rồi G1-pre --noop-score 7.2368421052631575. Chưa tự coi G1 đã qua.
Chỉ dùng dev-B nếu đủ cổng; reserve trước mọi run, paired control/candidate tính riêng.
E2 ask-continues và E3 recheck-empty-done CHƯA code; áp dụng winner thực đo, có thể baseline.
Nếu baseline vẫn tốt nhất sau E1-E3: dừng P2 hỏi theo §6.4; tiếp tục P4 độc lập.
P4 tiếp: ASR train khi model slot trống, slot filtering, final leakage audit và loader completion-only.
MLX stock PromptCompletionDataset bọc template lại; không đưa rendered strings thẳng vào loader này.
## Giả thuyết đang mở và bằng chứng
D2 format lệch đã xác minh, tác động score native chưa đo.
Train151/151 ask cuối chuỗi; ask+action không chứng minh phải tiếp tục sau ask.
Truncation control7/512=1.367%, chưa đủ điều kiện E4 trên control.
## Lỗi đã gặp và cách xử lý
Bare nohup không giữ job ổn định; dùng detach_job có session riêng và PID handshake.
Parity baseline attempt01 lệch1/26; sửa chunk512 boundary, attempt02 trùng26/26.
Native source/model/config đổi phải output mới; resume chỉ khi toàn bộ provenance giống.
## Compaction và checkpoint
CLI0.166.0; context window từng quan sát258400; setting180880 scope total, runtime áp dụng chưa xác minh.
Receipt ~/.codex/handoffs/context-compact/config-20261101T170809-4f639e30.json.
Chỉ native/documented compaction; không app-server mới hoặc sửa transcript; lưu file không phải compact.
Scheduled mỗi30phút ACTIVE: lifemate-l-u-handoff-v-ti-p-t-c-m-i-30-ph-t; không helpers/subagents.
Prompt research/lifemate/periodic-handoff-prompt.md; giữ pause/quyết định bắt buộc nếu có.
## Cần người quyết
Chưa có. Không merge/force-push/chi tiền/thêm model ngoài danh sách.
## Số lần đã dùng dev-B / validation
Dev-B1/6 (G0 gold replay), validation0/2; chỉ gate_passed=[G0].
P4 đã đọc id/audio_text held-out để dedup metadata; không labels/results/model eval.
outputs/splits.json bất biến SHA256 5ebddbe4a99ba835766e06f1e033cc9df36d14ed19624f409bd2d8af9b96cfa4.
