# D1 — Kiểm phép đo

**Replay gold không phát hiện lỗi.** Toàn bộ partition train 1.081 mẫu và dev-A 152 mẫu đều đạt 100/100; state hash, tool results, actual call log đều khớp; không có schema rejection. “Toàn bộ train” ở đây là partition được phép, không mở dev-B hoặc validation nằm trong file train gốc. Bằng chứng D-003: `outputs/v10-d/gold-replay.json`.

Tái tạo: `.venv-full/bin/python scripts/diagnose_v10.py gold-replay --root "$LIFEMATE_DATA_ROOT" --output outputs/v10-d/gold-replay-recheck.json`. Mỗi replay/intervention có một ToolEnv, không reset trong mẫu; oracle nằm ngoài pipeline.

| Điều kiện | Code thật / bằng chứng chính thức lưu tại máy | Test |
|---|---|---|
| Ghép call một-một, tên tool phải đúng; không ghép một gold hai lần | `evaluate.maximum_matches`, mô tả portal đã lưu trong `docs/CLAUDE_LIFEMATE_HANDOFF_MEGA_PROMPT.md` §B5 | `ScoreTests.test_one_to_one_matching_can_reassign` |
| Gold không rỗng, state sai thì 0; đúng state thì call F1 | `evaluate.score_calls`; cùng bản ghi portal | `test_state_gate_and_extra_calls` |
| Gold rỗng: chỉ prediction rỗng được 1 | `score_calls` | `test_empty_gold_and_strict_non_fuzzy_types` |
| Fuzzy token F1 **>0,6**, không phải ≥ | `token_f1/call_matches`; mô tả portal | `test_fuzzy_threshold_is_strict_and_accents_preserved` |
| Hash nộp phải khớp replay; missing prediction nhận 0 | `evaluate_train`; kit README §3–4 | `test_replay_checks_hash_missing_rows_and_recorded_timeout` |
| Timeout/lỗi thực thi nhận 0 | `score_with_recorded_timeouts`; quy tắc đã lưu trong docs | Cùng test replay, các test `submission_runtime` watchdog |
| Final_state chỉ chứa app thay đổi; merge vào state ban đầu | `evaluate_train`; README kit §2.1 | Gold replay 1.233 mẫu, test replay |
| State canonical: loại `_meta`, live apps và free-text; chuẩn hoá chuỗi/list scalar | Kit `train/zaic_tools/utils.py:canon,state_hash`, gọi trực tiếp từ runtime | Gold replay và `DiagnosticCanonicalTests` |
| Agent nộp mọi call thực thi, gồm call bị tool từ chối | Kit README §3; native controller + watchdog | Test runtime actual calls và replay |

**Chưa chứng minh proxy giống hoàn toàn scorer BTC.** Bộ kit có runtime và mô tả; chưa thấy full official scorer. NFC/lowercase + whitespace cho fuzzy, tập key optional phải bằng nhau và exact JSON types là lựa chọn của proxy. Bản ghi docs cũng đánh dấu những chi tiết này chưa xác minh. Gold tự khớp không chứng minh cách chấm mọi prediction khác gold. Giữ metric cố định cho tất cả thí nghiệm; không tự sửa scorer để tăng điểm.

**Đối chiếu cấp cấu hình, không tuning public.** BEST Kaggle dev-A audio 22,730263 so public do người dùng báo 22,59: lệch +0,140263. Main E5 dev-A 27,404971 so public 26,44: lệch +0,964971. Sự gần nhau chỉ hỗ trợ độ hợp lý tổng thể; tập khác nhau và chưa có CI cho public, không chứng minh từng điều kiện chấm. Không đọc prediction public.

V2 cùng 152 audio: main E5 tăng +4,674708 so BEST, CI95 [−0,274671;10,176261]; main FS0=23,503028, kém E5 −3,901942, CI95 [−10,095591;1,919134]. Timeout E5=3, FS0=4, đều 14 zero-call; E5 có 8 false-empty. Hash package, source, model và T4/FP16/pip đã qua `score_paired_main_audio.py`. Bằng chứng D-002: `outputs/v10-d/v2-score.json`. Không đổi BEST theo chỉ thị D.

Lưu ý sửa bối cảnh: bộ heldout150 có 46 zero-call/44 false-empty là **fast FT**, không phải main. Nguồn R và hash adapter: `.worktrees/train/research/lifemate/v9-r-fastpair-diagnostic.md`, `outputs/kaggle/v8-r-fastpair-h150-01/results/agent-pair/run.json`. Không gán kết quả này cho main.
