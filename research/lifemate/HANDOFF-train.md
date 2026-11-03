# HANDOFF v7 Phiên B (Train) — 2026-11-04T06:32:28+07:00, commit nền 62c7f96
## Job Kaggle đang chạy (tài khoản, slug, gửi lúc, update hiện tại / tổng, dự kiến xong)
- acc2: v6-ft-fast-epoch-01 COMPLETE lúc kiểm 06:26:28; đủ 131/131 update. Checkpoint 131 có loss nhỏ nhất 0,088440794; provenance giống hệt smoke. Đã giao model; tải bổ sung toàn bộ checkpoint còn lại, PID99324 start 06:31:39, log outputs/logs/v7-b-llm-fast-remaining-download-02.log.
- acc4: v6-ft-main-epoch-01, gửi 2026-11-04T00:32:56+07:00; RUNNING lúc 2026-11-04T06:26:29+07:00. Log gần nhất 108/307 update lúc 2026-11-04T06:11:27+07:00; chưa có ETA mới đã xác minh.
- Vòng sleep 900 PID99026, start thật 06:29:05, sẽ kiểm main khoảng 06:44:05; không push lại. Main có thể cần resume khi hết budget 11 giờ.
- acc5: v7-b-asr2-epoch-01 COMPLETE, đủ 792/792 update. Checkpoint 792 có heldout loss thấp nhất 0,451962; đã tải đủ 46 file, kiểm hash/provenance và journal.
## Model đã giao cho A (id, đường dẫn, heldout loss, A đã đo chưa, kết quả)
- asr-ft-epoch2-01 được A GIỮ lúc 05:48:29: audio152 đạt 18,283873, delta +3,465577; CI95 [−1,732340;8,958893]. Giữ theo nhánh delta ≥2; timeout 1→2 và empty 5→4 đạt guard. Registry evaluated_by_A đã ghi đầy đủ.
- FP16: models/v7-b-asr2-fp16-01; MLX8: models/v7-b-asr2-8bit-01. Heldout loss 0,451962; CPU CER13,0063%, tên17/26; Mac ASR CER12,8715%, P95 1,9126 giây. BEST của A nay có ASR2; chưa có kết luận tốc độ CUDA.
- llm-ft-fast-01 đã giao 06:31:43: models/v7-b-llm-fast-fp16-01 và models/v7-b-llm-fast-4bit-01; checkpoint 131, heldout 0,088440794; chờ A đo. Đã kiểm 124 lớp, 426 tensor text, hash/pin; FP16 4.539.265.536, MLX text 4.205.751.296, tổng MLX+ASR2 bảo thủ 5.138.201.600. training_render_needed vẫn false.
## Đã xong
- Prompt research/lifemate/codex-v7-B.md thay phạm vi v6 của riêng phiên B. Worktree .worktrees/train, chỉ commit/push codex/lifemate-train; không PR riêng, không sửa BEST/state/reservation của A.
- Đã tạo đúng một heartbeat LifeMate v7 B — tiếp tục mỗi giờ, id lifemate-v7-b-ti-p-t-c-m-i-gi. Không tạo lịch khác.
- ASR2 được v7 cho phép train mới hai epoch vì checkpoint 396 không thể kéo dài đúng scheduler/provenance. Smoke 5 update và continuation giữ nguyên byte payload, 4/4 preflight PASS.
- Gộp ASR2 CPU nice 19, kiểm đúng 196 lớp; MLX8 ép CPU. ASR có 782.426.112 tham số; tổng thận trọng cùng control LLM là 5.471.715.840, dưới giới hạn.
- CPU152 v7-b-asr2-cpu152-01 đã hoàn tất và PID 86384 đã kết thúc; dùng hai luồng, đúng ID/audio/hash control. Summary ở outputs/v7-b-asr2-cpu152-01/summary.json; đã journal đúng một dòng.
- Base ASR models/hf-qwen3-asr-native-v4-02 khớp pin, converter và mọi file. Manifest local/Kaggle khác byte nhưng trùng đúng cặp đã dùng để gộp checkpoint 396; bằng chứng trong train-state.
- Base LLM models/hf-qwen3.5-4b khớp pin và byte của cả hai smoke. Gộp bằng ../../.venv-torch-check/bin/python, chuyển MLX bằng ../../.venv-full/bin/python, nice 19 và kiểm RAM trước.
- LLM chuẩn có 426 tensor ngôn ngữ; FP16 runtime 4.539.265.536 tham số, MLX text 4.205.751.296. Converter bỏ vision đúng thiết kế, kiểm toàn bộ inventory với control và cả hai giới hạn tensor.
- 491 unittest PASS với DATA_ROOT/PYTHONPATH, Ruff lint/format 328 file PASS; log outputs/logs/v7-b-tests-17.log. Exporter nay đối chiếu checkpoint với minimum heldout sớm nhất và đúng update/attempt, có test; không đổi runtime train. CLI chuyển/đăng ký LLM bắt buộc chỉ rõ ASR đi kèm.
- Đã đọc kết quả A: ASR FT1 tăng audio 2,702780 điểm nhưng timeout 1→5 nên không giữ; không tính đó là model do B v7 giao.
- Audit partition: 803 nguồn train và 34 nguồn heldout không giao nhau, đều thuộc 1.081 train gốc; fast giữ 386/16 nguồn, main 803/34. Heldout đều chỉ có 4 ví dụ ASR; không suy chất lượng audio từ loss.
- Chuẩn bị outputs/v7-b-llm-common-heldout-01: đúng 48 ví dụ/16 nguồn train-heldout chung, cùng source/runtime bytes, không nạp model. scripts/prepare_llm_heldout_comparison.py có 5 test chống đổi target/runtime, overlap và sai hash.
- Báo cáo tiến độ research/lifemate/train-report-v7.md đã ghi trạng thái B1–B3; chưa kết thúc B4, chưa có LLM bàn giao.
- Trình so sánh heldout CUDA đã có code/test: giữ runtime NF4/FP16/FLA, cùng GPU/version/token và kiểm adapter/tensor; fixture preflight4 PASS. Chưa chạy CUDA; B2 nhanh ưu tiên trước smoke mới.
## Kế tiếp
- B1: kiểm main cách ít nhất 15 phút. Fast đang tải nốt; CLI files chỉ trả basename, kiểm đủ 135 file bằng multiset basename/size rồi hash toàn bộ đường dẫn thật. Giữ các file đã tải; không ghi đè.
- Nếu LLM hết phiên trước đủ epoch, dùng scripts/prepare_p2_llm_continuation.py từ checkpoint mới nhất đã kiểm; giữ GPU, dtype, version và mọi byte source/data. Acc5 hiện rảnh nhưng kiểm inventory/quota lại trước push.
- B2: fast đã hoàn tất CPU nice19; cả hai PID gộp/chuyển đã exit0. Main terminal thì chọn heldout, gộp/chuyển tuần tự với đủ RAM, kiểm từng lớp/hash/tensor và đăng ký cùng ASR từ BEST hiện tại; không inference/train Mac.
- B3: ASR-mix4 đã render ở outputs/v7-b-asr-mix4-bundle-01: 178 ví dụ ASR riêng, 712/2.984 lượt train, 91 heldout giữ nguyên byte. Preparer scripts/prepare_asr_mix_llm.py đã kiểm cả baseline fast/main; chưa chọn config/chưa push.
- Heldout fast 48/91 và main 91/91 không so loss trực tiếp. Dùng bộ common-heldout đã chuẩn bị để so hai adapter trên cùng CUDA runtime sau khi tải đủ; cần dựng notebook private, preflight4 và smoke trước. A vẫn quyết định bằng audio.
- Đọc kết quả A qua git fetch và git show origin/codex/lifemate-autopilot:research/lifemate/experiments.jsonl. Nếu outputs/BEST.json bật training_render_needed, render prompt mới vào output mới trước ASR-mix/LR.
- A đã hoàn tất v7-a1-asr2-agent-audio-152-01 và giữ model; không còn job đó khi kiểm 05:50. B chỉ cập nhật registry/state riêng; bằng chứng gốc ở journal A, không thêm journal row trùng model run.
## Giờ GPU (acc2, acc4, acc5)
- acc2 sau fast dùng 7,09 giờ/còn 22,91 lúc 06:27; thời gian train riêng 5,7361 giờ, không đồng nhất với quota chính xác từng job. acc4 dùng 2,31/còn 27,69 lúc 02:27 đã cũ; cập nhật sau job.
- acc5 kiểm lại 06:27 dùng 2,36 giờ/còn 27,64; ASR2 dùng khoảng 1,26 giờ theo chênh lệch quota làm tròn. Smoke trước đó khoảng 0,12 giờ.
- Reset đã ghi trong quota: 07/11 07:00 VN. Không gửi job dài khi tài khoản còn dưới 3 giờ; mỗi tài khoản một GPU job.
## Việc người dùng làm (chia sẻ notebook vào group)
- acc2 v6-ft-fast-epoch-01 và acc4 v6-ft-main-epoch-01: mở Share, thêm group Zalo AI Challenge 2026, quyền xem, giữ private. Link local ở outputs/kaggle/<job>/kernel/kernel-metadata.json.
- acc5 v7-b-asr2-s5-01 và v7-b-asr2-epoch-01, cả notebook/dataset: mở Share, thêm group Zalo AI Challenge 2026, quyền xem, giữ private. Link đầy đủ ở outputs/train-state.json mục share_actions, không đưa danh tính vào Git.
