# P-NOW — v11 ACTIVE
- Repo zaic; nhánh codex/lifemate-autopilot; user_paused=false; đĩa442GiB NORMAL.
- User cho tiếp tục18:13 ngày05/11; đúng một lịch P mỗi giờ ACTIVE; D/L PAUSED.
## Việc đang chạy
- P5 public634 MMR: part0 acc6 và part1 acc8,317 mẫu/job, private v1; mỗi job4h budget.
- Hai job RUNNING; lịch kiểm tiếp lấy từ run.json; P5monitor5435 là chủ poll duy nhất.
- P5monitor PID5435 là chủ duy nhất; outputs/v11-p/p5-monitor-01.json; poll cách>=10phút.
- R control150 COMPLETE:24,614 train-heldout; step4 đang chạy tới19:34; P xin cửa sổ dọn/build≤15phút sau đó.
## Một bước kế tiếp
- Chờ R nhả Mac, lấy khóa dọn/build≤15phút để bỏ bản sao pipeline01; dựng/kiểm Docker03. P5 terminal thì ưu tiên collect634/validate ngay.
- Supervisor16062 đang chờ R: outputs/v11-p/pipeline03-release-window-01.local.py; chờ khóa R trước dọn/build.
## Kết quả đã xác nhận
- BEST hiện MMR Kaggle30,557644 vs E5 27,404971; delta+3,152673; CI[-1,205253;7,747598].
- Timeout2/3; empty đúng8/6; false-empty8/8; đã cập nhật hai BEST(P11-178); chưa điểm public mới.
- MMR Mac gold40,717 vs31,469; audio29,723 vs23,863; chỉ sàng lọc, không suy T4/A30.
- P1 main E5 tăng+4,675 so22,730; timeout10→3. Pipeline02 public26,44; Docker/CPU/tar PASS.
- Pipeline03 CPU2 từng shard, preflight4, privacy/source-access PASS;772unittest/Ruff PASS(P11-179,184).
- Research53 fullmask chưa đủ điều kiện:79/246arg thiếu mô tả(P11-203). Research52 xong:52rawfield=4fuzzypass/12fuzzyfail/24exactfail/12keypresence;proxy≠official/finalstate(P11-200). Research51:23bindingpairs/5sources,0trongpilot32;chỉ exposure,không train/sửa(P11-196). Research50 xong:52rawfield lệch/34nguồn;30text/16ISOtime;8saiinstant,7thiếu/khôngparse,1naive;không sửa(P11-193). Research44 Kaggle: gain+3,153 gồm wrongtool+1,206;argument+1,112;extra+0,988;correct−1,118.
- Research45:37/38wrongtool có trace;23/51tool thiếu đã có trong demo,28vắng;1timeoutunknown;không shrink(P11-183).
- Research46 xong:28tool vắng=3bank/7eligibility/18finalselection;heldout78gold/90audio ở bước cuối(P11-187). Research40–43:9timestamp sai thời điểm;3nguồn đổi cueASR; trainmix phủ173/221temporal;pilot32 có6temporalpair. Chỉ mô tả.
## Hàng đợi
- R CUDApilot8updates: đang chấm step4 rồi step8 cùng E5/control150; chưa có gain model mới.
- P2 BM25/quota/anchor và P4 repair/R1 không qua cổng; không chạy lại. Reverse chỉ nếu MMR bị loại: nay không mở.
- Research48 Set-BM25 loạiCPU:coverage+14 nhưngextra+180gold/+100audio,stability113→140(P11-190);không sweep/model. Semantic117,65M: Research49 giữ nguyên candidate33, thêm đối chứng MMR và phải qua cả hai; CPUenv PASS(P11-201),chưa tải/nạp; sau P5/Docker và R.
- Docker03 giữ nguyên auto dtype đã đo FP16/T4; chưa A30/GPUcontainer, final_candidate=false.
- Chỉ giữ2gói/image và1tar. Pipeline02 tar còn local vì chưa có Drive mount; chưa tạo tar03.
- D.5 archiveP0 0,294GiB chờ khóa dọn và kiểm phục hồi; chưa xóa. Không sửa output/snapshot cũ.
## Giới hạn
- Dev-B2/6,validation0/2;P6 khoảng13–15/11; train full chỉ khi đúng lệnh; watchdog30; tensor5.321.691.648 PASS.
- Theo codex-v11-P.md,CHONG-QUEN-CONTEXT.md,disk-policy.md; không nộpportal, không helper, không kết thúc khi job chạy.
