# HANDOFF Phiên 2 (Mac) — 2026-11-03T15:53:05+07:00, commit nền ae7dd78
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
A1 full152 xong, exit 0, qua ASR filter; chuẩn bị A2 context smoke/full. Hiện slot model rảnh.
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
M1: đủ 152 ID, 40 mẫu giảm; nhóm khác 24, không call 8, mất thực thể hiện tại 6, chỉ timeout audio 2.
M1: CER 20,6708%, WER 36,5317%; current CER 19,7770%, history 21,4529%.
M1: mất 15/26 slot tên/chuỗi, 4/17 slot số; ASR P95 mỗi mẫu 1,8631 giây.
M2 smoke: outputs/m2-control-asr-smoke-v5-01/summary.json; một journal row, không phải bằng chứng quality.
M2 control: CER 20,6708%, WER 36,5317%, recall tên/chuỗi 11/26, P95 ASR 1,7761 giây.
Control khớp nguyên văn 534/534 transcript E5; summary outputs/m2-control-asr-v5-01/summary.json.
A1 conversion: models/qwen3-asr-0.6b-bf16-v5-01 từ base pin allowlist; hashes trong run.json và manifest.
A1 full: CER 20,6176%, WER 36,2171%, recall tên/chuỗi 11/26, P95 2,8282 giây; chưa promote agent.
M6 CPU bank E5a xong: 530 train, chỉ đổi user speech thành T009 ASR, max 892 token; chưa evaluation.
M6 giữ context/call/result/ranking; 337 unittest và Ruff xanh.
## Task kế tiếp và hàng đợi
M2 ưu tiên ASR vì recall tên/chuỗi chỉ 11/26; chưa quy kết 24 mẫu nhóm khác là lỗi ASR.
M2: asr_eval.py có resume theo hash source/model/audio, CER/WER current/history, slot và timing.
M2: context chỉ từ metadata tool đang cài và ASR lượt trước; không lấy gold/label/environment.
A3: control đã Vietnamese+greedy, API không beam; 534 transcript tối đa60 token so cap256, không có lý do đổi cap.
A5 đã có: 534/534 lượt không trùng trong mẫu. Bỏ A4 vì lỗi tên lớn hơn số/tiền/ngày.
E15 chưa sửa parser: 22 trường hợp gold có call/audio không có đều có final text, không validation error.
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
