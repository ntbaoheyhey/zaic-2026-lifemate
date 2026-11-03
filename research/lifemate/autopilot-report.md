# LifeMate — báo cáo tiến độ v4

Cập nhật 2026-11-03T07:03:31+07:00, HEAD ee7b670. Dự án đang chạy theo [prompt v4](codex-mega-prompt-v4.md), nhánh codex/lifemate-autopilot, [draft PR #7](https://github.com/ntbaoheyhey/zaic-2026-lifemate/pull/7) vào main. Không có yêu cầu dừng mới. Báo cáo này thay trạng thái tạm dừng cũ; lịch sử và quyết định cũ trong journal được giữ nguyên.

Cấu hình làm việc tốt nhất hiện tại là **C1+L3**, chưa phải ứng viên nộp đã xác minh. C1+L3 live audio đã hoàn tất: 14,427831 điểm, G2 vẫn trượt timeout; E5/E6 đã tích hợp, E5 full 152 đang chạy sau smoke không timeout/lỗi. Chưa có kết quả CUDA, adapter hoàn tất hoặc validation. Dev-B **2/6**, validation **0/2**; historical charges không thay đổi.

## Kết quả đã đo và luật chọn

Các điểm dưới đây là proxy nội bộ, không phải leaderboard. Dev-A có 152 ID cố định. Mỗi thí nghiệm chỉ đổi một yếu tố; không dùng lại dev-B để chọn cùng cấu hình.

| Cấu hình/run | Dev-A gold /100 | Dev-A audio /100 | Timeout M3 | P95 M3 giây | Quyết định hiện tại |
|---|---:|---:|---|---|---|
| G0 baseline | 16,217105 | 7,719298 | Gold 12; audio 4 | Gold 30,0255; audio 24,5846 | Control |
| C1 native, flag tắt | 29,088346 | 14,098884 | Gold 9; audio 8 | Gold 30,0214; audio 30,0188 | Promote theo v4; G2 trượt timeout |
| C1+L3 | 29,515977 | 14,427831 | Gold 6; audio 8 | Gold 29,9205; audio 30,0193 | Best làm việc; G2 fail timeout |
| C1+L4, L3 tắt | 29,351504 | Chưa đo | Gold 9 | Gold 30,0843 | Discard, không cải thiện latency |
| C1+L3+E9 | 26,725146 | Chưa đo | Gold 13 | Gold 30,0223 | Discard: delta −2,790831; timeout tăng 7 |
| C1+L3+E10 | 29,515977 | Chưa đo | Gold 7 | Gold 28,4831 | Discard: delta 0, CI [0; 0] |

C1 dev-B gold đạt 31,500000 so baseline 24,518939, delta +6,981061. Đó là số của C1 không L3; C1+L3 chưa có dev-B. G1 v3 trượt latency vẫn nằm trong lịch sử. V4 giữ C1 từ bằng chứng đã có, không tiêu thêm ngân sách; E2n, E3n và L1 vẫn bị loại sau regate.

V4 giữ một thay đổi khi delta và CI lower đều dương, hoặc delta ít nhất +2 điểm; empty không giảm quá 2 mẫu và timeout M3 không tăng quá 3. P95 M3 chỉ cảnh báo. Với thay đổi chỉ giảm latency, CI lower phải lớn hơn −1 và timeout giảm ít nhất 3 hoặc P95 giảm ít nhất 2 giây; vẫn giữ guard empty/timeout.

L3 delta +0,427632, CI [0; 1,118421] và timeout 9→6 nên được giữ theo luật latency. L4 không đạt luật này. E9 delta −2,790831, CI [−6,068961; 0,107939], empty mất một full-score và timeout 6→13 nên bị loại. E10 không đổi cả 152 điểm; P95 chỉ giảm 1,4374 giây và timeout tăng 1, nên không đạt cả luật latency. Vòng controller v4 đã chốt 2, discard liên tiếp 2/5; không áp plateau v3.

Nguồn: [regate v4](v4-regate.json), [E7/G2](e7-c1-audio-summary-v4-01.json), [L3](l3-v4-summary.json), [L4](l4-v4-summary.json), [E9](e9-v4-summary.json), [E10](e10-v4-summary.json). Smoke không phải bằng chứng chất lượng.

## Dữ liệu, training và tham số

G3 PASS với bundle đã kiểm hash: 3.389 train và 162 loss-heldout, cap 8.072, completion-only loss. Training và trajectory chỉ từ train gốc. T009 ASR đã được người dùng chấp nhận: 1.080 nguồn, 3.516 audio; không chạy lại. E8 dev-A ghi 19/46 slot gold-present bị mất và 331 gold-absent; E11 không đủ điều kiện vì nhóm số/tiền/ngày không phải nhóm mất lớn nhất.

BF16 và 4-bit LoRA smoke đều lỗi Metal resource limit (499000) trong gradient trước bước optimizer đầu tiên. Không có adapter hoặc checkpoint, không có tốc độ bước/loss để ước lượng epoch. Đây là blocker runtime, không phải bằng chứng fine-tune làm giảm chất lượng. Hai job CUDA chuẩn bị cho acc2/acc3 dùng checkpoint HF gốc; chỉ khác LR 1e-4 và 5e-5, phải giữ cùng GPU/dtype để so một yếu tố. T7/G4 chờ adapter thật; tối đa 3 lần điều chỉnh nếu quality không qua.

Best hiện dùng controller native, flag --block-repeated-calls, Qwen3.5-4B MLX 4-bit và chưa adapter. CLI mặc định native nhưng flag L3 không tự bật; cần flag explicit. CUDA dùng checkpoint HF gốc cùng allowlist/revision. ASR gốc Qwen/Qwen3-ASR-0.6B đã pin và port sang native Transformers bằng đổi tên tensor/config, giữ nguyên payload bytes.

Header và hash checkpoint thật: LLM 4.659.865.088 phần tử; ASR conservative 938.008.576; tổng **5.597.873.664**, dưới 6B, LLM dưới 5B. Model meta native ASR có 782.426.112 tham số duy nhất do embedding/head buộc chung. Không có adapter thực để cộng. Đây là audit artifact local, chưa thay thế kiểm model thực sau load trên CUDA.

ASR frontend đã đối chiếu với Qwen gốc: 78 câu tổng hợp cho token IDs giống nhau; bốn waveform tổng hợp cho input IDs, attention mask và số frame hợp lệ giống nhau. Sai khác feature lớn nhất khoảng 1,94e-5 giữa FFT Torch và NumPy. RoPE khớp tuyệt đối ở các ca prefill/decode đã kiểm. Đã sửa prompt để tránh semantics khác nhau của convenience helper giữa các bản Transformers. Xem [audit ASR](asr-portability-audit-v4-01.json). Chưa đo transcript parity bằng model hoặc chất lượng CUDA.

## Kaggle và bundle

| Tài khoản | Job hiện giao | Artifact local | Trạng thái |
|---|---|---|---|
| acc1 | T9 C1+L3 gold latency/parity | outputs/kaggle/t9-latency-c1l3/dataset-02 | 152 dev-A, 10 parity references, 229 file pins +152 initial hashes qua ToolEnv; chưa chạy |
| acc2 | T6-K LoRA LR 1e-4 | outputs/kaggle/t6k-lora-c1l3-main/dataset-02 | 3.389+162 train, 8 hashes; chưa chạy |
| acc3 | T6-K LoRA LR 5e-5 | outputs/kaggle/t6k-lora-c1l3-lr5e5/dataset-02 | Chỉ đổi LR, GPU/dtype phải khớp acc2; chưa chạy |
| acc4 | T7 gold/audio adapter | Chưa có adapter | Chưa chuẩn bị job đánh giá |
| acc5 | T11 C1+L3 live audio | outputs/kaggle/audio-c1l3-v4-01/dataset-04 | 152 dev-A, 534 audio, 764 file pins +152 initial hashes qua ToolEnv; chưa chạy |
| acc6 | Dự phòng | Chưa giao | Không tự dùng vượt quota |

Các job đều phải private. Không có Kaggle CLI/credential được cấu hình ở lần kiểm hiện tại; không có file results mới. Chỉ train đã lọc hoặc dev-A được upload; không dev-B/validation, supervision label hoặc final_state. Credential ở ngoài repo. Xem [phân công và README](../../kaggle/ACCOUNTS.md).

Bản acc5 dataset-04 là bản khuyến nghị, đã bỏ transcript gold, pin Transformers 5.13.0, dùng frontend ASR sửa theo Qwen gốc. Chỉ src/lifemate/asr.py khác source gold snapshot, đã ghi trong manifest. Watchdog 30 giây bao trùm ToolEnv, ASR của current/history audio, LLM và actual calls; load/reload model được đo riêng. Bộ nhớ peak bao gồm ASR. Các bản dataset cũ giữ nguyên để tra cứu.

T9/T11 chưa hoàn tất cho đến khi có số GPU thật. Ngưỡng CUDA: P95 ≤25 giây, timeout ≤2%, watchdog 30 giây; không suy tốc độ CUDA từ M3. Bundle hiện xuất JSONL runtime id/tool_calls/state_hash, chưa phải Docker/portal package đã đối chiếu hướng dẫn BTC. Chưa có kết quả G4/validation hoặc ứng viên cuối.

## Việc tiếp theo và kiểm chứng

C1+L3 full audio đã chấm: delta +6,708533 so baseline, CI [2,629037;11,245265], nhưng timeout8>4+3. So E7 delta+0,328947, CI lower0; audio/gold48,88%. Không dùng thêm held-out. E5 full152 đang chạy, supervisor 92486, worker 92487, bắt đầu 2026-11-03T07:02:18+07:00; source/bank giữ bất biến. E6 theo sau quyết định E5 với flags của best lúc đó. Tiếp E5 few-shot train-only và E6 trong allowlist; dừng nhánh controller sau 5 discard liên tiếp. Không sửa source job đang dùng.

Kiểm HEAD gần nhất: 289 unittest với LIFEMATE_DATA_ROOT, 5 Torch CPU checks, Ruff lint/format và notebook compilation xanh. Các test chứng minh chức năng/guard, không chứng minh model quality hoặc tốc độ GPU. HANDOFF giữ dưới 80 dòng; state cập nhật atomic. Mỗi model run có một dòng journal, tối đa một summary; historical charges và output cũ được bảo toàn.

E5 bank-v4-02 đã chuẩn bị 530 trajectory từ train gốc, loại 54 loss-heldout, 75 chuỗi quá 4 call và 421 ví dụ quá 896 token. Bank-01 bị loại vì API tokenizer trả mapping làm phép đếm ban đầu sai; chưa có model run nào dùng bank đó. Runtime E5 và JSON protocol cho E6 đã tích hợp sau khi job audio kết thúc; các file stage chỉ còn để tra cứu. Suite tích hợp hiện 289 tests xanh; parser XML khớp 472 lượt C1+L3 cũ. Token-only audit 152 dev-A đều chọn được 3 ví dụ, thêm tối đa 2.047/2.048 token, prompt tối đa 10.729; đó không phải model evaluation. E6 local đã kiểm template JSON và tensor conservative cả ASR 4.949.214.720, chưa load/chạy model.

Người dùng có thể chạy job private theo README khi tài khoản chưa được cấu hình cho agent. Nếu có CLI/credential hợp lệ, việc upload/chạy/tải kết quả đã được ủy quyền. Kết quả về outputs/kaggle/<job-id>/results/ để chấm local. Sau CUDA, T10 mới mở tối đa hai ứng viên, mỗi ứng viên một lần validation audio; không đổi cấu hình sau khi xem kết quả. Xem [checklist nộp bài](../../docs/submission-checklist.md). Người dùng tự nộp portal; phiên này không nộp.

## Toàn bộ lịch sử journal

Bảng giữ nguyên decision gốc của 89 dòng journal, gồm audit, reservation, smoke, lỗi và kết quả âm. Dấu — nghĩa là dòng không lưu score scalar trực tiếp. Các summary phía trên là kết luận hiện hành; gold replay 100 điểm chỉ kiểm scorer/runtime.

| ID | Partition | Decision gốc | Score ghi trực tiếp |
|---|---|---|---:|
| p0-cache-parity-01-cached | dev-A | investigate | — |
| p0-cache-parity-01-uncached | dev-A | investigate | — |
| P0-gold-replay-A-01 | dev-A | pass-audit | 100.000000 |
| P0-gold-replay-B-01 | dev-B | pass-audit | 100.000000 |
| p0-cache-parity-02-cached | dev-A | pass-parity | — |
| p0-cache-parity-02-uncached | dev-A | pass-parity | — |
| P0-control-dev-A-gold-01 | dev-A | reference | 16.217105 |
| E0-noop-dev-A-01 | dev-A | diagnostic-reference | 7.236842 |
| E1-native-smoke-01 | dev-A | superseded-implementation | — |
| E1-native-smoke-02 | dev-A | operational-pass | — |
| P4-training-partition-01 | train | prepared | — |
| P4-gold-trajectories-01 | train | gold-prepared | — |
| E1-native-parity-01 | dev-A | parity-pass | — |
| E1-native-dev-A-gold-01 | dev-A | not-promoted-latency | 29.088346 |
| E2-ask-continues-smoke-01 | dev-A | operational-pass | — |
| P4-loss-mask-audit-01 | synthetic-no-contest-data | training-integration-required | — |
| E2-ask-continues-dev-A-gold-01 | dev-A | discard | 16.217105 |
| P4-completion-loader-audit-01 | train | loader-audited | — |
| E3-recheck-empty-done-smoke-01 | dev-A | operational-pass | — |
| P4-slot-audit-implementation-01 | synthetic-tests | prepared | — |
| E3-recheck-empty-done-dev-A-gold-01 | dev-A | discard | 16.217105 |
| A0-E1-v3-regate-01 | dev-A | promoted-under-v3-latency-rule | 29.088346 |
| L-analysis-01 | dev-A | analysis-complete | — |
| L1-token-audit-02 | dev-A | analysis-complete | — |
| L1-compact-spec-smoke-01 | dev-A | smoke-complete | — |
| P4-exclusive-end-loss-01 | train-synthetic-cpu | implementation-verified | — |
| G1-pair-reservation-implementation-01 | synthetic-state | implementation-verified | — |
| P4-training-asr-preflight-01 | train-metadata | ready-for-queued-model-run | — |
| P4-gold-export-audit-01 | train | gold-export-audit-pass | — |
| CUDA-latency-preparation-01 | dev-A-preparation-only | prepared-not-executed | — |
| P4-ASR-augmentation-implementation-01 | train-implementation-only | implemented-tested-not-run | — |
| L1-compact-spec-dev-A-gold-01 | dev-A | discard | 26.296992 |
| E2n-smoke-01 | dev-A | crash-smoke-pass | — |
| P4-ASR-export-audit-implementation-01 | none-synthetic | implementation-tested-not-executed-on-ASR | — |
| E2n-dev-A-gold-01-user-pause-01 | dev-A | interrupted-user-pause | — |
| P5-LoRA-static-plan-01 | none-header-only | static-plan-complete-training-not-started | — |
| E2n-dev-A-gold-01-resume-01 | dev-A | resume-same-provenance | — |
| P5-checkpoint-storage-01 | synthetic-CPU | implementation-tested | — |
| RESUME-0-T001 | synthetic-CPU | resume-authorized-and-trainer-library-tested | — |
| E2n-dev-A-gold-01-resume-02-T002 | dev-A | resume-same-provenance | — |
| T004-E9-preparation-01 | original-train-aggregate-and-synthetic-cpu | prepared-WAITING-source-in-use | — |
| T006-E10-implementation-01 | none-cpu-synthetic | implemented-default-off-cpu-verified | — |
| E2n-dev-A-gold-01 | dev-A | discard | 29.088346 |
| T004-E9-integration-01 | cpu-only-implementation | implemented-default-off | — |
| E3n-smoke-01 | dev-A | crash-smoke-pass | — |
| T006-E10-parent-schema-preparation-02 | CPU-synthetic-only | prepared-awaiting-source-release | — |
| T012-P5-trainer-CPU-01 | synthetic-CPU | trainer-complete-CPU-only | — |
| E3n-dev-A-gold-01 | dev-A | discard | — |
| G1-baseline-C1-dev-B-gold-01-reservation | dev-B | reserved-before-either-run | — |
| G1-control-dev-B-gold-01-reservation | dev-B | reserved-not-started | — |
| G1-C1-dev-B-gold-01-reservation | dev-B | reserved-not-started | — |
| G1-control-dev-B-gold-01-launch-01 | dev-B | detached-started-not-evaluated | — |
| T005-E9-skip-01 | dev-A | skip-after-v3-plateau | — |
| G1-control-dev-B-gold-01 | dev-B | reference-complete-g1-pending | 24.518939 |
| G1-control-P95-definition-01 | dev-B | aggregate-timing-definition-corrected | — |
| G1-C1-dev-B-gold-01-launch-01 | dev-B | detached-started-not-evaluated | — |
| T006-E10-parent-schema-integration-03 | none (synthetic CPU tests) | integrate-default-off-parent-schema-correction | — |
| P4-train-ASR-01-launch-01 | train | detached-started-completion-pending | — |
| G1-C1-dev-B-gold-01 | dev-B | g1-failed-relative-latency | 31.500000 |
| G1-baseline-C1-dev-B-gold-01-decision-01 | dev-B | G1-FAIL-retain-C1-risk-no-default-switch | — |
| P4-train-ASR-01 | train | complete-verified | — |
| T007-E10-skip-01 | dev-A | skip-after-v3-plateau | — |
| T011-G2-audio-preparation-01 | dev-A-metadata | prepared-not-evaluated | — |
| G2-control-dev-A-audio-01-reservation-01 | dev-A | reserved-before-launch | — |
| G2-control-dev-A-audio-01-launch-01 | dev-A | detached-started-completion-pending | — |
| T014-CUDA-bundle-c1-03 | dev-A-preparation-only | superseded | — |
| T014-CUDA-bundle-c1-04 | dev-A-preparation-only | verification-rejected | — |
| T014-CUDA-bundle-c1-05 | dev-A-preparation-only | verification-rejected | — |
| T014-CUDA-bundle-c1-06 | dev-A-preparation-only | ready-not-executed | — |
| G1-recheck-v2-01 | none-existing-artifacts-only | G1-fail-relative-latency-reconfirmed | — |
| ORCH-v2-preparation-01 | none-existing-artifacts-only | ready-for-manual-start-not-launched | — |
| G1-v4-decision-01 | existing-metrics-only | promote-C1-under-v4-score-rule | — |
| G3-v4-final-01 | original-train-only | G3-pass | — |
| G2-control-dev-A-audio-01 | dev-A | audio-control-reference | 7.719298 |
| E7-C1-dev-A-audio-smoke-v4-02 | dev-A-smoke10 | crash-smoke-pass-with-one-timeout | — |
| E7-C1-dev-A-audio-01 | dev-A | G2-fail-timeout-guard | 14.098884 |
| L3-v4-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
| L3-v4-dev-A-gold-01 | dev-A | keep-latency-improvement | 29.515977 |
| L4-v4-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
| L4-v4-dev-A-gold-01 | dev-A | discard-no-latency-gain | 29.351504 |
| LoRA-bf16-smoke-v4-01 | train | failed-Metal-resource-limit | — |
| LoRA-4bit-smoke-v4-01 | train | failed-Metal-resource-limit-move-training-to-Kaggle | — |
| E9-v4-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
| E9-v4-dev-A-gold-01 | dev-A | discard-score-regression-and-timeouts | 26.725146 |
| E10-v4-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
| E10-v4-dev-A-gold-01 | dev-A | discard-no-score-gain | 29.515977 |
| L3-v4-audio-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
| L3-v4-dev-A-audio-01 | dev-A | G2-fail-timeout-guard | 14.427831 |
| E5-v4-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
