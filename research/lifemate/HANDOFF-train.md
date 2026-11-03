# HANDOFF v7 Phiên B (Train) — 2026-11-04T06:46:36+07:00, commit nền aa7a775
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, update hiện tại / tổng, dự kiến xong)
- ĐÃ DỪNG theo lệnh mới: “đọc rồi lưu handoff rồi dừng”. Đã đọc toàn bộ follow-up, lưu nguyên văn tại research/lifemate/codex-v7-B-kaggle-followup.md. Chờ người dùng cho tiếp tục; không tự kiểm Kaggle hoặc khởi chạy tác vụ.
- Heartbeat LifeMate v7 B — tiếp tục mỗi giờ, id lifemate-v7-b-ti-p-t-c-m-i-gi, vẫn PAUSED. Chưa bật lại, chưa đổi prompt lịch; khi được resume phải cập nhật prompt theo follow-up trước khi bật đúng lịch này.
- Chat này vẫn là phiên B trên .worktrees/train, nhánh codex/lifemate-train. Follow-up chung và mục B ghi đè phần khác của v7; phân công A trong AGENTS repo chính không chuyển chat B thành A.
- acc4 v6-ft-main-epoch-01: gửi 04/11 00:32:56 VN; lần kiểm cuối 06:26:29 RUNNING, log cuối 06:11 có 108/307 update. Giữ nguyên job; chưa kiểm lại sau lệnh dừng, chưa có ETA mới xác minh. Có thể cần resume sau budget 11 giờ.
- acc2 v6-ft-fast-epoch-01 COMPLETE lúc kiểm 06:26:28, đủ 131/131 update. acc5 ASR2 COMPLETE, đủ 792/792. Không push lại các run này.
- Monitor PID99026 và tải bổ sung PID99324 đã dừng lúc pause trước; các export/convert CPU đã exit0. Không có job mới trong lượt đọc follow-up. Không sửa job/state/reservation A hoặc C.
- acc5 v7-b-llm-common-s2-01 chỉ PREPARED, CHƯA upload dataset/push notebook. Acc5 không có job chạy theo inventory 39 notebook lúc 06:34; phải kiểm lại khi resume.
## Model đã giao cho A (id, đường dẫn, heldout loss, A đã đo chưa, kết quả)
- llm-ft-fast-01 đã giao local 06:31:43: models/v7-b-llm-fast-fp16-01 và models/v7-b-llm-fast-4bit-01; checkpoint-000131, heldout 0,0884407937422741. Registry chưa có kaggle_source; chưa có kết luận chất lượng audio của B.
- LLM local đã kiểm 124 lớp và 426 tensor text; FP16 4.539.265.536 tham số, MLX text 4.205.751.296. Giữ artifact và hash cũ làm lịch sử; không gộp/chuyển đổi lại trên Mac.
- asr-ft-epoch2-01: local models/v7-b-asr2-fp16-01 và models/v7-b-asr2-8bit-01, heldout 0,451962; registry chưa có kaggle_source đã xác minh theo follow-up.
- Lịch sử Mac của ASR2: A giữ audio152 đạt 18,283873, delta +3,465577; CI95 [−1,732340;8,958893], timeout 1→2, empty 5→4. Mac ASR CER12,8715%, tên17/26. Những số này chỉ là lịch sử, không dùng trực tiếp để giữ/bỏ trên Kaggle.
## Đã xong
- Fast và ASR2 train đã hoàn tất; fast selected checkpoint hash/provenance trùng smoke và được kiểm lại sau khi dừng tải. Journal train/export/convert giữ nguyên, không sửa lịch sử.
- Fast heldout giảm 50:0,096657 → 100:0,089840 → 131:0,088441; chưa có bằng chứng overfit để thử LR5e-5. Hai pipeline cap6144/cap8072 có heldout48/91 khác nhau, không so trực tiếp loss.
- Fast tải bổ sung còn dang dở: 48 file local và 2 partial. CLI files có 135 tên nhưng size không khớp bytes thật; không suy đủ từ exit0 hoặc file hiện diện. File bị ngắt không mang hậu tố partial cũng phải kiểm lại. Selected131 và model đã giao vẫn xác minh đầy đủ.
- Bộ chung outputs/v7-b-llm-common-heldout-01 gồm 48 ví dụ/16 nguồn train-heldout, 4 ASR. Common-s2 đã qua bốn layout thật trước Ruff format; phải preflight lại notebook hash cuối trước push. Chưa chạy CUDA.
- Code hiện tại đã qua 491 unittest với LIFEMATE_DATA_ROOT=data, Ruff lint/format 329 file; log outputs/logs/v7-b-tests-20.log. Lượt lưu follow-up chỉ sửa tài liệu/state, không chạy model hoặc sửa code.
- Bản bàn giao local ở commit 3ebd74d; bản pause/code smoke chuẩn bị ở 97b0792 đã push. Không có dataset/notebook mới được push từ follow-up.
## Kế tiếp
- Chỉ sau khi người dùng cho tiếp tục: đọc AGENTS, HANDOFF, train-state, outputs/BEST và models.json; kiểm PID/command/start thật. Áp dụng research/lifemate/codex-v7-B-kaggle-followup.md trước mọi chỉ dẫn cũ xung đột.
- MỌI train/inference/ASR CER/gộp adapter/chuyển đổi model của B phải trên Kaggle. Mac chỉ git/code/test/Ruff/preflight/đóng gói/CLI/chấm nhẹ/Docker theo follow-up. Không cần MLX nữa; ngoại lệ model Mac nếu Kaggle bị chặn chỉ thuộc A.
- Ưu tiên notebook Kaggle gộp LLM fast từ output train qua kernel_sources hoặc dataset private; kiểm checkpoint minimum heldout, pin/hash, từng lớp và tensor thật. Runner notebook mới chưa được viết; queue dùng đường dẫn placeholder, không chạy nguyên lệnh đó.
- ASR2: dùng output kernel sẵn có để xác minh hoặc gộp lại trên Kaggle, kiểm đủ từng lớp/tensor/hash; đo heldout350 và dev-A152 chỉ ASR trên Kaggle. Không train lại ASR2 chỉ để đổi nền đo.
- Bổ sung kaggle_source và hash vào từng mục outputs/handoff/models.json bằng cập nhật atomic, giữ metadata/đánh giá cũ. Chỉ công bố nguồn đã xác minh; không tải 9GB về Mac rồi upload lại. A/C dùng trực tiếp kernel output hoặc dataset private.
- Kiểm main cách ít nhất 15 phút; nếu hết phiên chưa đủ epoch thì dùng checkpoint tốt mới nhất và scripts/prepare_p2_llm_continuation.py, giữ GPU/dtype/version/source/data. Không train lại từ đầu khi checkpoint còn tốt; gộp cuối job trên Kaggle.
- Mọi giữ/bỏ mới dùng Kaggle T4×2, cùng dtype và pip; journal ghi platform=kaggle, gpu, dtype. Số train loss, smoke và Mac không thay quality gate của A. Các model cũ giữ lịch sử, B không sửa BEST.
- Common-s2 và ASR-mix4 vẫn chờ: preflight4 và smoke trước push; mix4 giữ 178 ASR riêng, 712/2.984 lượt cap8072, heldout91 nguyên byte. Chọn config bằng bằng chứng cùng heldout; nếu A bật training_render_needed thì render prompt mới ưu tiên. Cờ cuối đọc vẫn false.
- Chỉ dùng acc2/acc4/acc5. A dùng acc1, C dùng acc3. Nhường tài khoản phải ghi outputs/handoff/accounts.json; bên nhận chỉ dùng khi có dòng nhường, không tự lấy tài khoản của A/C.
- Giữ các file fast đã tải, chỉ xử lý bổ sung khi cần kiểm checkpoint; không tải trọng số gộp lớn về Mac. Đọc kết quả A qua git fetch/git show như v7, không journal trùng đánh giá của A.
## Giờ GPU (acc2, acc4, acc5)
- Quota đo theo yêu cầu riêng lúc 04/11 06:46 VN: acc2 dùng 7,09/còn 22,91 giờ; acc4 dùng 6,64/còn 23,36 giờ; acc5 dùng 2,36/còn 27,64 giờ. Tổng còn 73,91 giờ. Chỉ gọi quota, không kiểm status hoặc khởi chạy job; phiên vẫn PAUSED.
- Fast train wall 5,7361 giờ, không phải quota chính xác từng job. Mỗi tài khoản một GPU job; không gửi job dài khi còn dưới 3 giờ. Reset đã ghi 07/11 07:00 VN; đã kiểm quota riêng theo yêu cầu, không resume phiên.
## Việc người dùng làm (chia sẻ notebook vào group)
- Notebook/dataset luôn private. Với các run đã push trước: acc2 fast, acc4 main, acc5 ASR2 smoke/epoch, mở Share, thêm group Zalo AI Challenge 2026, quyền xem. Link chỉ ở metadata local hoặc train-state → share_actions, không commit danh tính.
- Không có yêu cầu Share mới vì chưa push thêm. Chờ người dùng cho tiếp tục; lịch vẫn PAUSED.
