# HANDOFF v7.2 Phiên B (Train) — 2026-11-04T14:23:40+07:00 — PAUSED
## Job Kaggle đang chạy
- Người dùng yêu cầu “dừng phiên này và lưu handoff”; user_paused=true, đúng lịch B PAUSED đã xác minh. Dừng poll/push/train/gộp/nghiên cứu tới khi được cho tiếp tục. Giữ job/claim Kaggle, không sửa lịch/state A/C.
- acc7 v7-b-main-resume-01: RUNNING lần kiểm 2026-11-04T14:18:58+07:00; log 2026-11-04T14:08:22+07:00 đạt249/307 update, bước mới nhất không skip. Budget đến18:47; runtime T4×2/FP16/pip khớp run trước. Không có log mới sau249.
- acc8 v72-b-acc8-gpu-smoke-01: push private thành công 2026-11-04T14:17:32+07:00; chưa poll lần đầu hoặc xác minh output. Hard limit300s; claim running. Mốc kiểm đầu 2026-11-04T14:22:32+07:00 không tự bật lại phiên.
- Main cũ acc4 ERROR vì budget11h; observed207/saved205, best200 loss0,067689581. Checkpoint200/205 đủ4 hash, CRC optimizer/RNG và16.232.448 tham số adapter đã kiểm.
## Model đã giao cho A
- llm-ft-fast-01: nguồn PEFT checkpoint131 đã giao; common heldout CUDA48 loss0,088440794,1262 token, token hash391164502c13…; không so trực tiếp với native main91.
- A đã loại fast trên Kaggle audio152: score18,0519, delta−4,6784 điểm, CI95[−11,3122;1,7802], timeout2. Summary/journal remote đã pin; registry giữ metadata và thêm evaluated_by_A/A_evaluations. LLM mới1 lần loại; startup lỗi không tính.
- asr-ft-epoch2-01: nguồn merged FP16 checkpoint792 và hash đã giao. BEST vẫn C1+L3+E5+L5+ASR2, training_render_needed=false; B không sửa BEST.
## Đã xong
- Đã mở lại B theo yêu cầu, xác minh lịch ACTIVE, rồi pause theo lệnh mới nhất. Commit pool acc8 là1c6cba6; phần dừng này sẽ commit/push riêng.
- acc8 token local mode600, đường dẫn cấu hình ~/.kaggle-acc8 dùng chung qua symlink; không commit credential/danh tính. kernels/datasets/quota CLI PASS30h; CPU smoke COMPLETE/PASS14:17, dùng0h và đã ghi đúng1 journal row.
- Mã B và đúng lịch B hỗ trợ acc1–acc8; tối đa3 tài khoản/phiên, ưu tiên/quota dự phòng3h và khóa mkdir giữ nguyên. Smoke CPU/GPU acc8 đều private, preflight4;501 unittest/Ruff344 file PASS, log outputs/logs/v72-b-acc8-unittest.log.
- Bộ dữ liệu main-resume khớp nguyên byte bản main trước; common heldout48 đã kiểm lại. Bộ gộp --portable-source sẵn sàng; các lệnh có điều kiện nằm trong train-state/llm_export_preparation/next_commands.
- Bộ thu terminal-metadata rồi selected-collect ở outputs/kaggle/v72-b-*.local.py: chỉ metadata/checkpoint chọn và boundary cuối nếu cần resume; kiểm hash/tensor/CRC, không nạp model Mac hoặc tải/gửi lại9GB base.
## Kế tiếp khi người dùng cho tiếp tục
- Kiểm job main hiện có trước, theo next_status_after và tối thiểu15 phút giữa các lần; không tạo trùng. Terminal thì lấy metadata, selected/boundary; epoch xong chọn minimum heldout, smoke gộp rồi xuất FP16 trên Kaggle và giao main qua models.json.
- Kiểm GPU smoke acc8, tải account-smoke.json nhẹ sau terminal; PASS khi đúng2 T4/Internet và elapsed≤300s. Khi PASS ghi done/giờ GPU/quota dưới khóa, thêm1 journal row, cập nhật bảng/registry onboarding. Khi ERROR ghi failed+unavailable và lý do; không tự coi acc8 đã sẵn sàng.
- B3: main48 sau B2, cùng token hash/GPU/dtype/pip với fast48. B4: ASR-mix4 đã render2.984 ví dụ cap8072,712 lượt từ178 ASR riêng; heldout91 nguyên byte. Chờ B2/chọn cấu hình; dừng nhánh nếu A loại2 model liên tiếp, không LR5e-5 khi chưa có overfit.
- Ước tính trước khi dừng: main17:30–18:00, gộp/bàn giao thêm30–90 phút nếu không lỗi; chưa phải cam kết hoàn tất mọi B3/B4. Chỉ kiểm lại khi được tiếp tục.
## Giờ GPU và giữ chỗ
- acc7 còn29,84h trước resume; acc4 còn18,58h sau main cũ; acc8 còn30h trước GPU smoke. Đo lại quota/inventory khi claim mới; reset07/11 07:00VN. B giữ2 claim running acc7/acc8; acc6 vẫn unavailable. Không giải phóng claim khi user pause.
- Pool acc1–acc8 theo bổ sung người dùng; không đọc accounts.json. Notebook/dataset private; không model Mac, dọn disk, portal hoặc chạy lại public.
## Việc người dùng làm
- Mở Share, thêm group Zalo AI Challenge 2026 quyền xem cho notebook smoke CPU/GPU acc8 và notebook/dataset resume/fast48 acc7. Link chỉ trong train-state/share_actions local.
- acc6 cần kiểm phone verification/quyền GPU; acc8 chưa xác minh GPU xong. Submission do A/C xử lý.
