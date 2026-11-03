# HANDOFF Phiên 2 (Mac) — 2026-11-03T15:36:10+07:00, commit nền 517c8a9
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
M0 hoàn tất; 325 unittest với LIFEMATE_DATA_ROOT và Ruff lint/format xanh. Không có job model đang chạy.
Đã kiểm PID, command và start time bằng job_status và ps; remote khớp nhánh Mac.
Nguồn chỉ thị là codex-mega-prompt-v5-phien2.md. user_paused=false trong p2_v5; không tạo lịch định kỳ.
## Cấu hình tốt nhất (tóm BEST.json; điểm dev-A gold/audio)
BEST.json: C1+L3+E5, native, chặn call lặp, bank outputs/e5-fewshot-bank-v4-02, budget 2048 token.
LLM Qwen3.5-4B MLX 4-bit; ASR Qwen3-ASR-0.6B MLX 8-bit, Vietnamese, không context/postprocess/adapter.
Đã đo gold 31,811821; audio 14,442356; timeout audio 8/152, P95 30,0176 giây.
Best mới là control audio cho v5. E5 trước đây chỉ cải thiện gold; chưa có tăng audio đáng tin so với L3.
Training bundle đúng cấu hình: outputs/e5-training-bundle-v4-01, 2450 train +91 loss-heldout.
## Task đã xong (mỗi task một dòng, kèm số chính)
M0: prompt/AGENTS mới; state còn 11 khóa, lịch sử v4 giữ nguyên ở outputs/autopilot-state-archive-v4.json.
M0: thêm gate v5 audio/controller/latency và tests; giữ nguyên legacy/v3/v4, khóa validation ở phiên Mac.
M0: BEST.json khớp hai run E5 đã đo; pub-baseline-01 được đánh dấu abandoned-by-user, không resume.
## Task kế tiếp và hàng đợi
M1: ghép 152 ID E5 gold/audio, đo CER/WER current/history, slot và ASR timing bằng output cũ.
M2: viết asr_eval.py và test; smoke rồi control ASR-only, A1 bf16, A2 context, A3 decode theo bằng chứng.
A5 cần kiểm dedup hiện có trước khi chạy; A4 chỉ làm nếu nhóm số/tiền/ngày đủ lớn.
Sau M2: M3 agent audio với ASR thắng; M4 L5 đã đăng ký 3 giây; M5, M6, M7 và M8 theo v5.
L5 patch: outputs/l5-prepared-v4-01/integration.patch; kiểm base hashes trước áp dụng.
CPU làm song song job model; không sửa source mà job đang dùng. Mỗi model run một journal row.
## Ngân sách (dev-B x/6)
Dev-B 2/6, không giảm historical charges. M8 chỉ khi best tăng ít nhất 3 điểm audio dev-A.
Validation 0/2 thuộc Phiên 1; không chạy validation ở đây.
## Kết quả từ Phiên 1 đã đọc
Sau git fetch, chưa có origin/codex/lifemate-cuda; chưa đọc được experiments-cuda.jsonl.
Không sửa .worktrees/, nhánh hoặc file của Phiên 1. Kaggle/CUDA/LoRA/bundle cuối thuộc Phiên 1.
## Đã bỏ qua vì bị cấm
Không chạy tiếp pub-baseline-01; giữ output dở. Không merge/force-push, chi tiền, thêm model/data hoặc nộp portal.
Không dùng helper, subagent hoặc AI khác. Không tạo checkpoint, heartbeat hay backup định kỳ.
## Việc người dùng làm
Chưa cần thao tác từ người dùng; phiên Mac tiếp tục tự thực hiện hàng đợi v5.
