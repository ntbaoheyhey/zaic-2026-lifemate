# HANDOFF v6 — 2026-11-03T23:35:20+07:00, commit nền 7fd30bd
## Đang làm (job Mac: PID, log, dự kiến xong; job Kaggle: tài khoản, slug, gửi lúc)
A: merge origin/codex/lifemate-cuda đã sạch; 420 unittest, 15 Torch checks và Ruff đều xanh. Phiên này chỉ CPU/Kaggle.
Mac do phiên submission giữ: PID supervisor 20543, worker 20544, bắt đầu 23:06:27; log outputs/logs/pub-l5-01-worker.log; phiên đó ước lượng xong 04/11 lúc 02:45.
## BEST
C1+L3+E5+L5; gold 32,425856, audio 14,818296; timeout 1/152, P95 28,0554 giây.
ASR gốc 8-bit và Qwen3.5-4B 4-bit; chưa giữ ASR hoặc LLM fine-tune.
## Đã xong
Nghiên cứu LLM: research/lifemate/llm-backup-research-v6.md có 126 dòng; đề xuất Qwen3-2507 và Granite4 Micro chưa kiểm chứng; chưa chạy model mới.
A1: e8cc5fa lưu việc dở CUDA/training; 378 unittest, 10 Torch checks, Ruff lint/format xanh.
A2: merge 6ab0d2d đã push; PR #8 ghi chuyển công việc sang PR #7, hai journal/HANDOFF CUDA giữ nguyên.
Đã lưu prompt v6, cập nhật AGENTS, tiếp tục state atomic và giữ reservation/job của phiên khác.
FLA cap6144 đo 5 update, trung vị ổn định 149,514 giây so Torch 238,715; loss hữu hạn, chưa chứng minh chất lượng.
B: converter ASR đã có kiểm hash, đảo tên tensor không đổi payload, bf16/8bit và kiểm tổng tham số; chưa chạy model.
D: tải FLA cũ, P95 31,026 giây và timeout 2/2; đã journal, chưa qua latency.
D: acc1 v6-cuda-warm-s2-01 gửi 23:21:43; RUNNING ở lần kiểm gần nhất, mốc kiểm tiếp theo trong state.
C: resume giữ best qua nhiều phiên; exporter CPU FP16 kiểm từng lớp LoRA, converter MLX 4-bit khớp control đã có code.
C6: 436 unittest, 17 Torch checks và Ruff xanh; chưa gộp/chuyển model thật vì Mac có reservation.
B2: đã thêm prompt/AGENTS, adapter so control và B theo ngưỡng CER 2 điểm + recall tên tăng; 441 unittest/Ruff xanh.
## Kế tiếp
Nghiên cứu LLM còn chờ Mac: tối đa Granite rồi SEA-LION, smoke 10 → 152 gold; tải/kiểm hash và MLX 4-bit trước. Không có lệnh tự chạy.
A3: đã kiểm 23 job và tải ba kết quả; ASR control train-heldout 108 mẫu/350 audio, CER 19,9005%, WER 35,2383%.
C: cap8072-s5-01 ERROR trước model load: guard NF4 khóa cap6144; đã journal, giữ output.
C: cap8072-s5-02 đã private push acc3 lúc 23:30:55; status đầu tiên không trước 23:40:55.
Mac: đợi mọi reservation active released, chuyển ASR fine-tune bf16/8-bit rồi smoke/full asr_eval, qua lọc mới agent audio.
B2 sau B: PhoWhisper rồi Whisper turbo đã có command trong queue; cập nhật đường dẫn summary B thật trước khi chạy.
Gipformer cần kiểm tensor/backend Mac trước khi xếp lệnh; không Kaggle, không đổi configs/BEST, chưa có số CER mới.
E5a rồi E13 chỉ khi B xong/chờ Kaggle; R1 audio bỏ vì gold trượt.
## Kaggle
Quota mới: acc1 dùng 4,95h; acc2 0,95h; acc3 0,69h; acc4 0h; acc5 0,98h; mỗi tài khoản được 30h.
Đã kiểm trực tiếp 23:14:29: cả 23 job đều terminal, không RUNNING/QUEUED; tải xong ba kết quả còn thiếu.
FLA cap8072 v5 giữ nguyên; v6-01 lỗi guard trước load; v6-02 đã gửi T4 x2, budget 4.200 giây.
## Ngân sách
Dev-B 2/6, validation 0/2, chưa dùng thêm; phiên v6 quản lý cả hai theo task F.
## Reservation của phiên submission
Hai reservation llm-backup-* đang waiting, không giữ Mac; pub-l5-01 vẫn active, PID 20543/20544 đã kiểm lúc 23:45, bắt đầu 23:06:27.
pub-l5-01 active; model-research-asr released sau khi báo cáo xong. Không sửa reservation hoặc output của hai phiên.
## Đã bỏ qua vì bị cấm
Không job model Mac mới khi reservation active; không browser, helper, public Kaggle, portal, Drive, trả phí, merge main hoặc lịch mới.
## Việc người dùng làm
Chưa cần thao tác. Chưa có bundle CUDA cuối đã kiểm; mốc freeze 16/11 chưa được submission-checklist xác nhận.
