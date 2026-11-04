# HANDOFF v7.2 Phiên B (Train) — 2026-11-04T12:43:29+07:00 — PAUSED
## Job Kaggle đang chạy
- Người dùng yêu cầu “tạm dừng”; user_paused=true, đúng lịch B đã PAUSED và xác minh. Dừng theo dõi/nghiên cứu/push; giữ job Kaggle và claim acc7 running. Không đổi trạng thái hoặc lịch A/C.
- acc7 v7-b-main-resume-01: lần kiểm cuối RUNNING lúc 12:32:48; log lúc 12:35:50 xác nhận 218/307 update, bước mới nhất không skip. Giữ best200; budget đến 18:47. Runtime sau cài đặt T4×2/FP16/Torch/Transformers/PEFT khớp run trước.
- Main cũ acc4 v6-ft-main-epoch-01 ERROR11:36 do hết budget11h; run207 update nhưng boundary hoàn chỉnh205. Checkpoint200 loss0,067689581 là minimum heldout91; không so trực tiếp với fast48.
- Đã kiểm hash4 file mỗi checkpoint200/205, CRC optimizer/RNG và16.232.448 tham số adapter; gói resume368.367.414byte, không tải base/gộp9GB. Claim acc4 failed và rảnh.
## Model đã giao cho A
- llm-ft-fast-01: kaggle_source PEFT checkpoint131 đã kiểm; common heldout CUDA48 COMPLETE,1262 completion token, loss0,088440794, T4×2/FP16/pip khớp train. Registry thêm common_heldout_cuda, giữ nguyên đánh giá A.
- asr-ft-epoch2-01: nguồn merged FP16 checkpoint792 cùng hash đã giao. Số Mac chỉ lịch sử; không đổi BEST hay suy ra chất lượng agent từ loss.
## Đã xong
- Fast48 acc7 private COMPLETE11:38; runtime/input/checkpoint/hash và đủ48 mẫu PASS. Claim done, dùng0,16h theo quota30→29,84; đúng1 journal row và1 summary.
- Main cũ ghi đúng1 journal row và1 summary; GPU thực chưa xác định vì thiếu quota ngay trước run, không dùng wall time thay. Quota sau còn18,58h.
- Resume preflight4 PASS trên notebook hashc2d3d2ee…;499 unittest và Ruff lint/format344 file PASS, log outputs/logs/v7-b-resume-tests-27.log. Dataset READY trước push; chọn acc7 có quota29,84h cao nhất đủ điều kiện.
- B hiện chỉ giữ1 claim bận trên acc7; không đụng claim/state/lịch A/C. acc6 vẫn unavailable vì GPU smoke thiếu nvidia-smi; acc7 smoke T4×2/Internet PASS.
- Bước gộp hỗ trợ --portable-source: chỉ checkpoint được chọn và metadata boundary cuối, không phụ thuộc quyền kernel chéo account; preflight4 checkpoint thật PASS,501 unittest/Ruff344 file PASS. Dùng tùy chọn này khi B2 xong.
- Chuẩn bị bộ thu checkpoint cục bộ: terminal-metadata rồi selected-collect trong outputs/kaggle/v72-b-*.local.py; kế hoạch fast/main cũ và chặn job RUNNING PASS. Chỉ tải selected, thêm boundary cuối khi cần resume; hash/tensor/CRC; không nạp model Mac.
## Kế tiếp khi người dùng cho tiếp tục
- B2: kiểm đúng resume hiện có trước; không trước 12:47:48 cho status và 12:50:50 cho log, các mốc này không tự bật phiên. Terminal thì lấy metadata, checkpoint selected và boundary cuối nếu cần resume; kiểm provenance/hash/tensor/CRC. Epoch xong chọn minimum heldout, gộp trên Kaggle và giao main.
- B3: main48 sau B2, cùng token hash391164502c13…/runtime/GPU/dtype với fast48; A quyết agent audio. Fast48 đã xong, không chạy lại.
- B4: ASR-mix4 đã render178 ASR riêng thành712 lượt/2.984 train cap8072, heldout91 nguyên byte. Chờ B2/chọn config; training_render_needed=false; không LR5e-5 khi thiếu overfit, dừng nhánh nếu A loại2 model liên tiếp.
- Khi cần push chọn lại quota/inventory/claim trong khóa, ưu tiên A đánh giá rồi B resume rồi C deploy rồi B biến thể. Không đọc accounts.json, không dọn disk hoặc model Mac.
## Giờ GPU
- acc7 còn29,84h trước resume11:43; acc4 còn18,58h sau main11:36. Các số khác trong bảng dưới là snapshot lịch sử10:25, phải đo lại trước claim; reset07/11 07:00VN.
## Việc người dùng làm
- Notebook/dataset resume acc7 và fast48 private: mở Share, thêm group Zalo AI Challenge 2026 quyền xem. Link ở outputs/train-state.json/share_actions local, không commit danh tính.
- Kiểm phone verification/quyền GPU acc6; chưa dùng tới khi smoke GPU đạt. Submission do A/C xử lý, người dùng tự nộp portal.
## Kiểm 7 tài khoản (quét theo yêu cầu10:25 VN)
| Tài khoản | Token OK | CLI OK | GPU OK | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | OK | OK | Đã có run T4×2 | 22.28 | A control đang chạy |
| acc2 | OK | OK | Đã có run T4×2 | 22.85 | Rảnh ở lần kiểm inventory |
| acc3 | OK | OK | Đã có run T4×2 | 25.3 | A trial đang chạy |
| acc4 | OK | OK | Đã có run T4×2 | 19.73 | B train chính đang chạy |
| acc5 | OK | OK | Đã có run T4×2 | 27.55 | Common smoke đã xong |
| acc6 | OK | OK | ERROR / unavailable | 30.00 | Thiếu nvidia-smi dù yêu cầu T4×2; kiểm phone/GPU, chưa dùng |
| acc7 | OK | OK | PASS T4×2 + Internet | 30.00 | CPU và GPU smoke private đều PASS |
