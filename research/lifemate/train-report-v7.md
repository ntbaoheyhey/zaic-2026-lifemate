# Báo cáo phiên B Train v7.2 — 2026-11-04T12:22:11+07:00

B ACTIVE, lịch B ACTIVE. Đã resume train chính bằng job private v7-b-main-resume-01 trên acc7 lúc11:47:04, từ checkpoint205/307, giữ checkpoint200 tốt nhất. Budget 7 giờ; RUNNING lúc 12:17:35, log xác nhận 212/307 update lúc 12:19:47. Kiểm tiếp từ 12:32:35. Source, dữ liệu, optimizer/RNG, T4×2, FP16 và pip giữ nguyên.

| Run | Kết quả đã xác minh | Bàn giao / bước tiếp |
|---|---|---|
| v6-ft-fast-epoch-01 | COMPLETE131/131; checkpoint131, heldout gốc0,088440794 | Nguồn PEFT và hash đã giao A |
| v6-ft-main-epoch-01 | ERROR do budget11h; observed207, saved205; best200 loss0,067689581 | Resume cùng provenance; epoch chưa hoàn tất |
| v7-b-main-resume-01 | RUNNING acc7 lúc 12:17:35; log 212/307, bước mới nhất không skip | Còn 95 update; chưa có heldout mới; chọn best cuối epoch rồi gộp trên Kaggle |
| v7-b-asr2-epoch-01 | COMPLETE792/792; heldout0,451962382 | Nguồn merged FP16 đã giao A |
| v7-b-llm-common-s2-01 | COMPLETE, smoke2 ví dụ PASS | Đúng runtime T4×2 FP16; smoke không phải agent quality |
| v7-b-llm-common-fast48-01 | COMPLETE48 ví dụ,1262 token, loss0,088440794 | Token hash391164502c13…; chờ main48 cùng nền; dùng0,16h GPU |

Không so loss fast48 với main91. So sánh chung phải khớp token hash, GPU/dtype/pip và provenance. A quyết model bằng đánh giá agent CUDA; số Mac cũ chỉ lịch sử. Registry fast đã bổ sung common_heldout_cuda, giữ nguyên đánh giá A và BEST.

Checkpoint200/205 đã kiểm đủ4 hash, CRC optimizer/RNG và16.232.448 tham số adapter. Resume preflight4,499 unittest và Ruff344 file PASS. Chỉ tải checkpoint nhỏ; không tải model gộp9GB về Mac. Main cũ thiếu quota chính xác ngay trước run nên chưa ghi GPU thực; quota sau18,58h. acc7 trước resume29,84h.

ASR-mix4 đã chuẩn bị2.984 ví dụ cap8072, gồm712 lượt từ178 ASR riêng, heldout91 nguyên byte. Chờ B2/chọn cấu hình; training_render_needed=false, chưa có dấu overfit để chạy LR5e-5 hoặc2 model bị A loại liên tiếp.

acc6 unavailable do thiếu nvidia-smi trong GPU smoke; người dùng kiểm phone/GPU. acc7 đã PASS T4×2/Internet. Người dùng mở Share, thêm group Zalo AI Challenge 2026 quyền xem cho notebook/dataset resume và fast48 trên acc7; link trong train-state/share_actions local. Submission do A/C xử lý.
