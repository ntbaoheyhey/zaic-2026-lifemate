# Báo cáo phiên B Train v7.2 — 2026-11-04T14:23:40+07:00 — PAUSED

Người dùng yêu cầu dừng và lưu handoff. B user_paused=true, đúng lịch B PAUSED đã xác minh. Giữ main-resume acc7 và GPU smoke acc8 cùng claim running; không poll/push hoặc nghiên cứu tiếp đến khi người dùng cho phép. Main lần kiểm RUNNING14:18:58; log gần nhất249/307 lúc14:08:22.

| Run | Kết quả đã xác minh | Bàn giao / bước tiếp |
|---|---|---|
| v6-ft-fast-epoch-01 | COMPLETE131/131; checkpoint131, heldout gốc0,088440794 | Nguồn PEFT và hash đã giao A |
| v6-ft-main-epoch-01 | ERROR do budget11h; observed207, saved205; best200 loss0,067689581 | Resume cùng provenance; epoch chưa hoàn tất |
| v7-b-main-resume-01 | RUNNING14:03; log249/307 lúc14:08 | Còn 58 update ở log cuối; giữ best200 đến khi có đủ kết quả epoch |
| v7-b-asr2-epoch-01 | COMPLETE792/792; heldout0,451962382 | Nguồn merged FP16 đã giao A |
| v7-b-llm-common-s2-01 | COMPLETE, smoke2 ví dụ PASS | Đúng runtime T4×2 FP16; smoke không phải agent quality |
| v7-b-llm-common-fast48-01 | COMPLETE48 ví dụ,1262 token, loss0,088440794 | Token hash391164502c13…; chờ main48 cùng nền; dùng0,16h GPU |

Không so loss fast48 với main91. So sánh chung phải khớp token hash, GPU/dtype/pip và provenance. A quyết model bằng đánh giá agent CUDA; số Mac cũ chỉ lịch sử. Registry fast đã bổ sung common_heldout_cuda, giữ nguyên đánh giá A và BEST.

Checkpoint200/205 đã kiểm đủ4 hash, CRC optimizer/RNG và16.232.448 tham số adapter. Resume preflight4,499 unittest và Ruff344 file PASS. Chỉ tải checkpoint nhỏ; không tải model gộp9GB về Mac. Main cũ thiếu quota chính xác ngay trước run nên chưa ghi GPU thực; quota sau18,58h. acc7 trước resume29,84h.

ASR-mix4 đã chuẩn bị2.984 ví dụ cap8072, gồm712 lượt từ178 ASR riêng, heldout91 nguyên byte. Chờ B2/chọn cấu hình; training_render_needed=false, chưa có dấu overfit để chạy LR5e-5 ; A mới loại1 model LLM.

acc6 unavailable do thiếu nvidia-smi trong GPU smoke; người dùng kiểm phone/GPU. acc7 đã PASS T4×2/Internet. Người dùng mở Share, thêm group Zalo AI Challenge 2026 quyền xem cho notebook/dataset resume và fast48 trên acc7; link trong train-state/share_actions local. Submission do A/C xử lý.

Đã chuẩn bị bộ thu kết quả nhẹ: metadata trước, chỉ tải checkpoint được chọn và boundary cuối nếu cần resume; kiểm hash, tensor và CRC optimizer. Kế hoạch thử fast/main và chặn RUNNING PASS; không nạp model Mac. Bộ gộp portable trước đó có 501 unittest/Ruff và preflight 4 bố cục PASS.

A ghi loại LLM fast trên Kaggle audio152 lúc14:06:52: delta−4,6784 điểm, CI95[−11,3122;1,7802]. Đây là lần loại thứ nhất; lỗi startup trước đó không tính. BEST do A giữ nguyên.

Người dùng đã thêm acc8: token local mode600, CLI/kernels/datasets/quota PASS30h, CPU smoke COMPLETE/PASS, GPU smoke private đã push và chưa kiểm terminal; chưa xác minh T4×2/Internet. Mã pool8 qua501 unittest và Ruff.
