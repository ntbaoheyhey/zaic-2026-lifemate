# HANDOFF v6 — 2026-11-04T00:24:24+07:00, tiếp tục từ b8ca9f8
## Đang làm
Ưu tiên hai pipeline LLM theo bổ sung người dùng; cap6144 acc2, cap8072 acc4, resume acc5. Hai notebook private RUNNING lúc 00:09; kiểm tiếp từ 00:19:22. Bản epoch sẽ resume checkpoint smoke khi đạt.
CPU ASR v6-asr-ft-cpu-152-01 đã xong 152/152; một journal row, summary trong output. CUDA conv smoke acc1 đã push 00:09; cache riêng acc3 đã push 00:16 sau bốn preflight; kiểm tiếp từ 00:26:17.
Mac GPU/MPS vẫn do pub-l5-01 giữ; PID 20543/20544, bắt đầu 23:06:27; không sửa reservation hoặc source snapshot của phiên đó.
## BEST
C1+L3+E5+L5; gold 32,425856, audio 14,818296; timeout 1/152, P95 28,0554 giây. Qwen3.5-4B MLX4 + Qwen3-ASR MLX8; chưa giữ fine-tune.
## Đã xong
A đã merge nhánh CUDA, giữ nguyên lịch sử CUDA và worktree cũ; không chạy lại.
FLA cap6144 smoke trước: loss hữu hạn, steady median 149,514 giây/update so Torch 238,715. Đây chỉ là runtime, chưa có điểm adapter.
B CPU 152 mẫu/534 audio: CER 14,0972%, WER 23,2403%, tên/chuỗi 15/26, số 14/17, tiền tệ 2/3. So control: CER −6,5737 điểm, tên 11→15; backend/precision khác, MLX/agent gate còn chờ.
Hai notebook v6-ft-fast-s5-01 và v6-ft-main-s5-01 qua bốn bố cục; dataset file rời để kiểm mount rõ hơn sau lỗi input trước load.
454 unittest, hai request check và một test hybrid cache thật trên mô hình nhỏ CPU đạt; Ruff lint/format xanh. Đã push code CPU lane chỉ nhận evaluator ASR, giữ nguyên model lane/reservation.
C6 exporter CPU kiểm từng lớp và converter MLX4 đã có; chưa gộp LLM thật vì chưa có checkpoint được heldout chọn.
D warmup T4: 1/2 timeout, P95 30,3389 giây; vẫn trượt latency, không đủ cổng public Kaggle. Đã journal.
Cap8072-s5-02 lỗi input trước model load, không có update; đã journal, giữ output cũ.
B2 đã có prompt, adapter và queue; sau B và khi Mac rảnh, không đổi registry/BEST tự động.
Đã lưu hai bổ sung fine-tune/FT1 và tự tạo public vào mục 6–7 prompt v6, AGENTS và state.
Đóng gói giữ đúng timeout/max_steps/max_tokens/context_limit trong BEST; 454 test và Ruff xanh, watchdog vẫn bắt buộc 30 giây.
## Kế tiếp
Hai smoke LLM và conv đã kiểm lúc 00:19, lần tới từ 00:29:54; cache từ 00:26:17. Qua smoke thì dùng prepare_p2_llm_continuation để resume một epoch, checkpoint mỗi 5 update, eval mỗi 50, early stop ba lần không cải thiện.
Cap6144: ceil(1044/8)=131 update ×149,514/3600 ≈5,44 giờ, chưa gồm eval/setup/I/O; cap8072 cần số đo thật.
Adapter nhanh xong: CPU merge, MLX4, đếm tensor, FT1 state; Mac rảnh đo ASR-only audio, LLM-only gold/audio, FT1 audio theo gate.
BEST đổi đủ gate thì tạo tối đa hai public/ngày; chỉ Kaggle khi đúng cấu hình/GPU qua 152 dev-A (≤3 timeout, delta Mac ≥−1); chưa qua thì Mac snapshot/smoke5/full.
E5a rồi E13 sau ưu tiên fine-tune. Không chạy lại R1/T009.
## Kaggle
Quota acc1 kiểm 00:07 dùng5,13h/còn24,87h; acc2/acc4 kiểm23:54 dùng0,95h/0h. Acc3 kiểm00:14 dùng0,73h/còn29,27h; acc5 0,98h là số cũ, cần kiểm trước dùng.
Hai dataset và notebook mới private, T4×2; cả hai dataset ready trước push. Mọi danh tính và link ở metadata local trong outputs/kaggle, không commit.
Kiểm danh sách theo đúng chủ: mọi job gần đây acc2 khớp terminal state, acc4 không có run mới từ tháng 9; không trùng GPU job.
## Ngân sách
Dev-B 2/6, validation 0/2; chưa dùng thêm. Không thay BEST bằng số smoke/train loss.
## Reservation của phiên submission
pub-l5-01 active; model-research-asr released; hai llm-backup waiting. Giữ nguyên mọi metadata và reservation của phiên khác.
## Đã bỏ qua vì bị cấm
Không MPS job mới khi reservation active; ngoại lệ CPU ASR do bổ sung mới cho phép. Không browser, helper, lịch mới, public Kaggle, portal, Drive, trả phí hoặc merge main.
## Việc người dùng làm
Với mỗi dataset/notebook mới: mở Share, thêm group Zalo AI Challenge 2026, quyền xem; giữ private. Link hai LLM, CUDA convolution và CUDA cache đã gửi chat; metadata local: outputs/kaggle/v6-ft-{fast,main}-s5-01/{kernel,upload}, outputs/kaggle/v6-cuda-{conv,cache}-s2-01/{kernel,dataset}.
Chưa có bundle CUDA cuối đã kiểm; mốc freeze 16/11 chưa được checklist xác nhận. Người dùng tự upload submission đã PASS khi có.
