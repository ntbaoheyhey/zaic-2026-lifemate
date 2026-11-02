# LifeMate — báo cáo tiến độ khi tạm dừng theo yêu cầu

Cập nhật 2026-11-02T12:33:17+07:00. **Đã tạm dừng theo yêu cầu của bạn. Không có model job đang chạy.** E1–E3 đã hoàn tất và chấm đủ152 mẫu mỗi lượt. Bạn đã cho phép tối đa2 thí nghiệm tối ưu độ trễ native, giữ nguyên mọi cổng, rồi yêu cầu dừng trước khi triển khai; hiện0/2 thí nghiệm được bắt đầu. Chỉ tiếp tục khi bạn yêu cầu resume. Chưa hoàn thành chương trình hay có ứng viên nộp bài. [PR #6](https://github.com/ntbaoheyhey/zaic-2026-lifemate/pull/6) giữ draft vào `codex/lifemate-baseline`.

## Kết quả đã đo

Cùng 152 ID dev-A, Qwen3.5-4B MLX4bit, gold transcript, 30 giây/mẫu, greedy, max_tokens256, max_steps10, context16384. Đây là điểm proxy nội bộ, không phải leaderboard. E2/E3 dựa trên retained baseline, không cộng tiếp vào native vì native chưa qua latency guard.

| Run | Điểm /100 | Delta so control | CI95 paired | Timeout /152 | P95 giây | Quyết định |
|---|---:|---:|---|---:|---:|---|
| Control G0 | 16.2171 | — | — | 12 | 30.0255 | Mốc so sánh, retained |
| E1-native-dev-A-gold-01 | 29.0883 | +12.8712 | [7.1926, 18.8347] | 9 | 30.0214 | not-promoted-latency |
| E2-ask-continues-dev-A-gold-01 | 16.2171 | +0.0000 | [0.0000, 0.0000] | 15 | 30.0343 | discard |
| E3-recheck-empty-done-dev-A-gold-01 | 16.2171 | +0.0000 | [0.0000, 0.0000] | 15 | 30.0334 | discard |

E1 native tăng 12.8712 điểm, 34 mẫu tăng/8 giảm/110 bằng; nhóm has_write tăng từ16.6517 lên29.2621. Cận dưới CI95 dương nhưng P95>25s, timeout9/152>2%. E1 không được promote theo §6.2/G1. E2 và E3 đều có delta0, CI[0,0], cả152 điểm bằng control và timeout tăng12→15. E3 nhắc kiểm tra lại ở8 mẫu; không cải thiện điểm.

Quy tắc “control vẫn tốt nhất sau E1–E3” được hiểu theo tiêu chí giữ/bỏ đầy đủ, không chỉ xếp điểm. Baseline vẫn retained; không tự nới latency hoặc chuyển E4–E6. Đây cũng là3 vòng liên tiếp không được giữ. Điều kiện chuyển tiếp khi E1–E6 đã chạy hết chưa thỏa.

## E0 và xác minh template

Do-nothing=7.2368/100, state match36/152; control=16.2171, state match53/152. State match đơn lẻ không đủ chứng minh hoàn thành nhiệm vụ. Gold replay A/B đạt100/100 là kiểm runtime/scorer, không phải chất lượng model. Control truncation7/512=1.3672%, chưa đáp ứng điều kiện>3% để chạy E4 trên retained baseline.

Template local nhận `tools=`, history `tool_calls`, role `tool`, dạng `tool_call/function=/parameter=`. Test tổng hợp xác minh giữ `x-ref`, `x-match`, `required`, marker decode; không có label sentinel. Native cache parity36/36 model outputs,29 cache hits, prediction giống nhau. Baseline parity sau sửa ranh giới chunk512 đạt26/26; lần đầu25/26 đã ghi kết quả âm. Nguồn: `p1-native-template-evidence.json`, `p1-diagnosis.md`, `e1-native-parity-01.json`.

## Cổng và cấu hình hiện giữ

- G0 qua: split cố định, scorer/replay, parity, resume/provenance, control152.
- G1 chưa qua: native thiếu latency; E2/E3 không tăng điểm. Không dùng dev-B xác nhận khi chưa đủ điều kiện.
- G2 chưa chạy: chưa so audio của ứng viên đủ điều kiện.
- G3 chưa qua: mới gold preparation, loader và slot-audit code; thiếu train ASR, lọc/trajectory ASR, final leakage audit và thống kê cuối.
- G4 chưa chạy: chưa fine-tune; custom exclusive-end MLX loss còn cần tích hợp.
- G5 chưa chạy: validation, CUDA/A30, adapter portability và bundle nộp chưa xác minh.

Retained: controller baseline, `ask_continues=false`, `recheck_empty_done=false`, Qwen3.5-4B MLX4bit; ASR đã chọn Qwen3-ASR-0.6B8bit nhưng các điểm trên là gold-only. Không adapter/model phụ. Declared total5,597,873,664; tensor audit conservative cả quant auxiliary5,471,715,840; LLM riêng dưới5B. Đây là audit artifact local, chưa chứng nhận bản CUDA cuối.

MLX allocator peak quan sát trong traces (GiB, không phải tổng RAM/RSS): control=3.5; E1=3.582; E2=3.5; E3=3.5. Chưa đo peak training hay audio+LLM cho ứng viên cuối.

## P4 đã chuẩn bị

Original train1081, bỏ1 near-duplicate;1026 train+54 train-heldout theo nhóm transcript. Replay1080 mẫu,2472 calls, một ToolEnv/mẫu; mỗi renderer baseline/native có3370 train+182 loss-heldout assistant examples. Parser round-trip7104/7104. Raw completion loader tránh bọc template lần2, mask prompt/padding; audit tokenizer thật baseline giữ3552, native giữ3391/bỏ161 vượt8192. 8192 là cap audit, chưa phải cấu hình P5 cuối.

MLX0.32.2 default loss có exclusive-end bug trong mask padding được tái hiện bằng synthetic CPU; chưa sửa dependency, cần custom loss trước training. Slot audit đã có8 test, phân biệt gold-absent và ASR-lost, kiểm cả history user; chỉ số/chữ tiếng Việt cơ bản. Lọc bảo thủ có thể loại tham chiếu suy ra, enum, ngày tương đối dù ASR đúng; không quy những trường hợp gold-absent thành lỗi ASR. Chưa chạy ASR audit thật. Toàn repo138 unittest pass, không skip; Ruff lint/format pass.

## Ngân sách và truy cập dữ liệu

Dev-B1/6 (G0 gold replay), validation0/2. Không thay `outputs/splits.json` (SHA256 `5ebddbe4a99ba835766e06f1e033cc9df36d14ed19624f409bd2d8af9b96cfa4`). Held-out id/audio_text chỉ dùng metadata dedup, ghi riêng; không lấy held-out làm few-shot/training. Dữ liệu/audio/weights/raw traces giữ gitignored. Không model mới, chi tiền, helper/subagent, merge hay force-push.

## Nhật ký đầy đủ của chương trình v2.1

Bảng lấy từ toàn bộ `experiments.jsonl` tại thời điểm dừng. Điểm replay là audit, smoke/parity/synthetic không phải model score.

| ID | Partition | Score nếu có | Quyết định | Kết quả/lý do |
|---|---|---:|---|---|
| p0-cache-parity-01-cached | dev-A | — | investigate | 25/26 exact model outputs; final predictions identical; G0 exact parity not met |
| p0-cache-parity-01-uncached | dev-A | — | investigate | 25/26 exact model outputs; final predictions identical; G0 exact parity not met |
| P0-gold-replay-A-01 | dev-A | 100.0000 | pass-audit | All gold targets replay and state hashes match; not model accuracy |
| P0-gold-replay-B-01 | dev-B | 100.0000 | pass-audit | All gold targets replay and state hashes match; not model accuracy |
| p0-cache-parity-02-cached | dev-A | — | pass-parity | 26/26 model outputs exact; predictions identical; no timeout/error; genuine cache hits observed |
| p0-cache-parity-02-uncached | dev-A | — | pass-parity | 26/26 model outputs exact; predictions identical; no timeout/error; genuine cache hits observed |
| P0-control-dev-A-gold-01 | dev-A | 16.2171 | reference | Complete 152-ID baseline for P2; no improvement claim |
| E0-noop-dev-A-01 | dev-A | 7.2368 | diagnostic-reference | Control is better by 8.9803 points; noop still matches initial target state on 36/152 |
| E1-native-smoke-01 | dev-A | — | superseded-implementation | Static policy audit found no-Markdown/no-explanation instruction was lost during removal of manual JSON format; restore it before E1 evaluation. Smoke not used to choose quality winner. |
| E1-native-smoke-02 | dev-A | — | operational-pass | Complete prediction/trace pairs; no quality selection from smoke. Native cache parity pending. |
| P4-training-partition-01 | train | — | prepared | Removed one near-duplicate; 1026 train and 54 train-heldout. No held-out evaluation and G3 remains pending. |
| P4-gold-trajectories-01 | train | — | gold-prepared | 1080 source samples replayed once; 3552 assistant examples per renderer; parser round-trip 7104/7104. ASR and final G3 audit pending. Not a model-quality measurement. |
| E1-native-parity-01 | dev-A | — | parity-pass | 36/36 exact model outputs and identical predictions. Diagnostic timeout120s; not quality or 30s latency evidence. |
| E1-native-dev-A-gold-01 | dev-A | 29.0883 | not-promoted-latency | Significant score gain, but P95 exceeds25s and timeout rate exceeds2%; baseline remains the retained control under prompt6.2. |
| E2-ask-continues-smoke-01 | dev-A | — | operational-pass | Complete10 pairs, zero execution errors/timeouts; feature exercised. No quality selection from smoke. |
| P4-loss-mask-audit-01 | synthetic-no-contest-data | — | training-integration-required | Installed default_loss uses target_index <= sequence_length; the first padding target is counted when a sequence is padded. The exclusive end must be respected by the eventual training loss. |
| E2-ask-continues-dev-A-gold-01 | dev-A | 16.2171 | discard | Zero paired score gain for all152 cases; timeouts increased12 to15 and P95 exceeds25s. Keep flag off and retained baseline. |
| P4-completion-loader-audit-01 | train | — | loader-audited | Validated every retained example with pinned tokenizer. Baseline kept3552; native kept3391/drop161 above8192. No model training and G3 still pending ASR. |
| E3-recheck-empty-done-smoke-01 | dev-A | — | operational-pass | Complete10 prediction/trace pairs without execution errors. Smoke is not quality evidence; the recheck branch is covered by synthetic unit tests. |
| P4-slot-audit-implementation-01 | synthetic-tests | — | prepared | Train ASR slot-presence filtering implemented and tested; no model quality claim; G3 remains pending |
| E3-recheck-empty-done-dev-A-gold-01 | dev-A | 16.2171 | discard | Zero paired gain across all152 cases; timeout increased12 to15, P95=30.0334s. Flag remains OFF. Baseline retained after E1-E3 triggers section6.4 stop and user decision. |

## Quyết định đã chốt và việc làm sau khi bạn tiếp tục

Điều kiện dừng §6.4 đã được thực thi. Bạn đã chọn **cho phép tối đa2 thí nghiệm riêng tối ưu độ trễ native, giữ nguyên mọi gate**. Ngay sau đó, bạn yêu cầu dừng và ghi báo cáo; quyền này được lưu nhưng chưa sử dụng (0/2). Hiện không còn câu hỏi quyết định pending.

Khi bạn yêu cầu tiếp tục: trước hết phân tích timing/truncation từ traces sẵn có để xác định prefill, decode, số lượt hay retry đang chiếm thời gian. Sau đó chốt tối đa2 thay đổi, mỗi thí nghiệm đổi1 yếu tố và dùng cùng ID/control/provenance. Giữ nguyên tiêu chí tăng điểm, timeout và P95; không tự hạ deadline để tạo số đo đẹp hay nới cổng. Native đã có bằng chứng tăng điểm, nhưng chưa có bằng chứng các tối ưu mới sẽ đạt gate.

P4 còn: ASR trên original train, lọc slot/trajectory ASR, final leakage audit và thống kê cuối; tích hợp custom exclusive-end loss trước training. P5 chỉ bắt đầu khi đủ điều kiện. Toàn bộ việc này đang tạm dừng; lịch checkpoint chỉ lưu trạng thái, không tự khởi động lại.

Giả thuyết chưa kiểm chứng: nguồn latency native; tỷ lệ slot bị ASR làm mất; lợi ích của LoRA. Không lấy static review, unit test hoặc gold replay làm bằng chứng tăng điểm.
