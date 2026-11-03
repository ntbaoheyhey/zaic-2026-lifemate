# HANDOFF v7 Phiên B (Train) — 2026-11-04T06:37:17+07:00, commit nền 3ebd74d
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, update hiện tại / tổng, dự kiến xong)
- ĐÃ TẠM DỪNG theo người dùng: “lưu handoff rồi tạm dừng, đợi mình nói tiếp tục”. State user_paused=true. Không tự kiểm Kaggle, tải, push notebook hoặc chạy job mới cho đến lệnh “tiếp tục”.
- Heartbeat LifeMate v7 B — tiếp tục mỗi giờ, id lifemate-v7-b-ti-p-t-c-m-i-gi, đã PAUSED. Không tạo lịch khác.
- acc4 v6-ft-main-epoch-01: gửi 04/11 00:32:56 VN; lần kiểm cuối 06:26:29 RUNNING, log cuối 06:11 có 108/307 update. Không huỷ job, không kiểm thêm sau lệnh dừng. Chưa có ETA mới đã xác minh; có thể cần resume sau budget 11 giờ.
- acc2 v6-ft-fast-epoch-01: COMPLETE lúc kiểm 06:26:28, đủ 131/131 update. Checkpoint 131 được heldout chọn; đã giao model. Không push lại.
- Đã dừng monitor PID99026 (start thật 06:29:05) và tải bổ sung PID99324 (start thật 06:31:39); ps xác nhận không còn. Hai tiến trình CPU export/convert cũng đã exit0. Job và reservation của A giữ nguyên.
- acc5 v7-b-llm-common-s2-01 mới PREPARED, CHƯA upload dataset hoặc push notebook; không có model run để journal. Acc5 không có job chạy theo inventory 39 notebook lúc 06:34.
## Model đã giao cho A (id, đường dẫn, heldout loss, A đã đo chưa, kết quả)
- llm-ft-fast-01 giao lúc 06:31:43 qua outputs/handoff/models.json: models/v7-b-llm-fast-fp16-01 và models/v7-b-llm-fast-4bit-01; checkpoint-000131, heldout 0,0884407937422741. Chờ A đo audio; chưa kết luận chất lượng hoặc tốc độ CUDA.
- LLM gộp CPU nice19, kiểm đúng 124 lớp và 426 tensor ngôn ngữ. FP16 4.539.265.536 tham số; MLX text 4.205.751.296; tổng bảo thủ MLX4 + ASR2 là 5.138.201.600. Hash/pin và lượng tử affine group64 khớp control.
- asr-ft-epoch2-01 được A GIỮ lúc 05:48:29: audio152 đạt 18,283873, tăng 3,465577 điểm; CI95 [−1,732340;8,958893]. Giữ theo nhánh delta ≥2, timeout 1→2 và empty 5→4 đạt guard.
- ASR: models/v7-b-asr2-fp16-01 và models/v7-b-asr2-8bit-01; heldout 0,451962. CPU CER13,0063%, tên17/26; Mac CER12,8715%, P95 1,9126 giây. BEST của A có ASR2; B không sửa BEST.
## Đã xong
- Phạm vi theo research/lifemate/codex-v7-B.md; chỉ worktree .worktrees/train và nhánh codex/lifemate-train. Không PR riêng; không sửa state/reservation của A, không dùng acc1/acc3.
- ASR2 đã train hai epoch, gộp/chuyển CPU, lọc CPU152 rồi được A giữ. Journal riêng research/lifemate/experiments-train.jsonl; registry giữ đánh giá của A.
- Fast provenance trùng đúng smoke và bundle train; lịch sử heldout 50:0,096657 → 100:0,089840 → 131:0,088441. Chưa có bằng chứng overfit để thử LR5e-5.
- Fast selected checkpoint đã tải đủ, hash/provenance kiểm trước export và kiểm lại sau khi dừng tải. Ba run train/export/convert đã có đúng một journal row mỗi run; commit bàn giao 3ebd74d đã push.
- Tải toàn bộ fast còn dang dở: 48 file local và 2 file .kaggle-partial, inventory CLI có 135 tên. CLI files trả basename và size bất nhất với bytes thật; không dùng size đó để kết luận đầy đủ. Exit0 sau SIGINT cũng không chứng minh đã tải đủ. File bị ngắt không có hậu tố partial cũng phải kiểm lại; không ghi đè artifact đã xác minh.
- Notebook heldout chung dùng đúng runtime NF4/FP16/FLA, GPU/version/token và tensor; chỉ dữ liệu train-heldout. Hai cap có heldout 48/91 khác nhau, không so trực tiếp loss. Bộ chung có 48 ví dụ/16 nguồn, gồm 4 ASR.
- Smoke common-s2 đã qua 4/4 layout thật trước Ruff format. Đã đồng bộ notebook định dạng cuối vào kernel local; phải preflight lại đúng hash cuối trước push khi được resume. Source/data/archive không đổi; chưa chạy CUDA.
- 491 unittest với LIFEMATE_DATA_ROOT=data và PYTHONPATH=src:scripts PASS; Ruff lint và format 329 file PASS. Log outputs/logs/v7-b-tests-20.log. Đã sửa import thừa/định dạng notebook, không thay runtime train đang chạy.
- Một lỗi lệnh tiện ích do escape xuống dòng lặp đã kết thúc; thao tác dùng Python chuẩn sau đó thành công. Không để lệnh lỗi tự chạy lại.
## Kế tiếp
- Chỉ sau lệnh “tiếp tục”: đọc AGENTS, HANDOFF này, train-state và BEST; kiểm PID/command/start thật. Bật lại đúng heartbeat hiện có, không tạo mới; giữ mọi state/reservation của phiên khác.
- Kiểm main bằng scripts/check_training_jobs.py, cách ít nhất 15 phút. Nếu terminal chưa đủ epoch, tải và kiểm checkpoint mới nhất rồi dùng scripts/prepare_p2_llm_continuation.py; giữ GPU, dtype, version và byte source/data. Không train lại từ đầu khi checkpoint tốt.
- Hoàn tất tải fast vào outputs/kaggle/v6-ft-fast-epoch-01/results, giữ bản đã xác minh; kiểm mọi checkpoint còn lại và file bị ngắt. Selected checkpoint 131 và model bàn giao không phụ thuộc phần tải bổ sung này.
- Với common-s2: preflight lại archive thật bốn layout; kiểm acc5/quota và private trước upload/push. Chỉ smoke2 trước phép so đủ 48 mẫu. Tên/link Share ghi local trong train-state khi thực sự push.
- Main xong thì chọn checkpoint minimum train-heldout, gộp FP16 và chuyển MLX4 tuần tự CPU nice19 khi RAM đủ, kiểm hash/tensor rồi đăng ký atomic. Không inference/train LLM trên Mac.
- ASR-mix4 sẵn ở outputs/v7-b-asr-mix4-bundle-01: 178 ASR riêng, 712/2.984 lượt cap8072, heldout91 giữ byte. Chọn cấu hình B1 bằng bằng chứng so sánh cùng heldout trước khi push; chưa gửi mix. training_render_needed cuối kiểm false; nếu A bật thì render prompt mới được ưu tiên.
- Đọc kết quả A qua git fetch và git show origin/codex/lifemate-autopilot:research/lifemate/experiments.jsonl. Registry llm-ft-fast-01 đang chờ A, ASR2 đã giữ; không journal trùng đánh giá của A.
## Giờ GPU (acc2, acc4, acc5)
- acc2 sau fast dùng 7,09/còn 22,91 giờ lúc 06:27; train wall riêng 5,7361 giờ, chưa có quota chính xác từng job vì mẫu trước nằm giữa run. Không gán nhầm wall time thành quota.
- acc4 dùng 2,31/còn 27,69 giờ lúc 02:27 là số cũ; job vẫn có thể tiêu quota. acc5 kiểm lại 06:27 dùng 2,36/còn 27,64 giờ; ASR2 khoảng 1,26 giờ theo chênh quota làm tròn.
- Reset đã ghi trong quota 07/11 07:00 VN. Chỉ acc2/acc4/acc5, một GPU job mỗi tài khoản; không job dài khi còn dưới 3 giờ. Không dùng dev-B/validation/public của phiên B.
## Việc người dùng làm (chia sẻ notebook vào group)
- acc2 v6-ft-fast-epoch-01, acc4 v6-ft-main-epoch-01 và acc5 v7-b-asr2-s5-01/v7-b-asr2-epoch-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem, giữ private. Link chỉ ở metadata local hoặc outputs/train-state.json → share_actions.
- Nhắn “tiếp tục” khi muốn phiên B làm tiếp. Không có yêu cầu Share mới cho common-s2 vì chưa push.
