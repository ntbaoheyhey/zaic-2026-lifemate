# P-NOW — v11 ACTIVE
- Repo zaic; nhánh codex/lifemate-autopilot; user_paused=false; đĩa451GiB NORMAL.
- User cho tiếp tục18:13 ngày05/11; đúng một lịch P mỗi giờ ACTIVE; D/L PAUSED.
## Việc đang chạy
- P5 public634 MMR: part0 acc6 và part1 acc8,317 mẫu/job, private v1; mỗi job4h budget.
- part0 RUNNING18:31, poll>=18:41; part1 RUNNING18:32:31, poll>=18:42:31.
- P5monitor PID5435 là chủ duy nhất; outputs/v11-p/p5-monitor-01.json; poll cách>=10phút.
- R ACTIVE: remaining32 control02 snapshot19file, Mac tới18:46; P không tranh khóa/sửa R.
## Một bước kế tiếp
- Chờ R nhả Mac, lấy khóa dọn5phút để bỏ bản sao pipeline01; dựng/kiểm Docker03. P5 terminal thì ưu tiên collect634/validate ngay.
- Script chuẩn bị: outputs/v11-p/prepare-mmr-release-01.local.py; chưa chạy/build.
## Kết quả đã xác nhận
- BEST hiện MMR Kaggle30,557644 vs E5 27,404971; delta+3,152673; CI[-1,205253;7,747598].
- Timeout2/3; empty đúng8/6; false-empty8/8; đã cập nhật hai BEST(P11-178); chưa điểm public mới.
- MMR Mac gold40,717 vs31,469; audio29,723 vs23,863; chỉ sàng lọc, không suy T4/A30.
- P1 main E5 tăng+4,675 so22,730; timeout10→3. Pipeline02 public26,44; Docker/CPU/tar PASS.
- Pipeline03 CPU2 từng shard, preflight4, privacy/source-access PASS;772unittest/Ruff PASS(P11-179,184).
- Research44 Kaggle: gain+3,153 gồm wrongtool+1,206;argument+1,112;extra+0,988;correct−1,118.
- Research45:37/38wrongtool có trace;23/51tool thiếu đã có trong demo,28vắng;1timeoutunknown;không shrink(P11-183).
- Research40–43:9timestamp sai thời điểm;3nguồn đổi cueASR; trainmix phủ173/221temporal;pilot32 có6temporalpair. Chỉ mô tả.
## Hàng đợi
- R CUDApilot8updates đã export step4/8; control02 xong mới chấm cùng nền; chưa có gain model mới.
- P2 BM25/quota/anchor và P4 repair/R1 không qua cổng; không chạy lại. Reverse chỉ nếu MMR bị loại: nay không mở.
- Semantic117,65M: kế hoạch Research33 train-heldout, chưa nạp; sau P5/Docker và lượt R, cần control MMR hiện hành trước agent.
- Docker03 giữ nguyên auto dtype đã đo FP16/T4; chưa A30/GPUcontainer, final_candidate=false.
- Chỉ giữ2gói/image và1tar. Pipeline02 tar còn local vì chưa có Drive mount; chưa tạo tar03.
- D.5 archiveP0 0,294GiB chờ khóa dọn và kiểm phục hồi; chưa xóa. Không sửa output/snapshot cũ.
## Giới hạn
- Dev-B2/6,validation0/2;P6 khoảng13–15/11; train full chỉ khi đúng lệnh; watchdog30; tensor5.321.691.648 PASS.
- Theo codex-v11-P.md,CHONG-QUEN-CONTEXT.md,disk-policy.md; không nộpportal, không helper, không kết thúc khi job chạy.
