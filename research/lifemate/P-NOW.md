# P-NOW — v11 ACTIVE
- Repo zaic, nhánh codex/lifemate-autopilot; user_paused=false; đĩa 451 GiB, NORMAL.
- Chỉ một lịch A mỗi giờ ACTIVE, nối chat P hiện tại; D/L PAUSED (P11-061).
## Việc đang chạy
- MMR gold152: supervisor10072/worker10073, bắt đầu13:56, hạn15:51;41/152 lúc14:06; R giữ lượt Mac kế tiếp.
- Kết quả MMR: outputs/v11-p/v11-p-main-mmrquota-gold152-01.jsonl; supervisor cùng tên có hậu tố -supervisor.
- P4repair COMPLETE13:49: gold+0,5263<1 nên loại; không audio (P11-123).
- Tokenizer MMR/reverse: 598 case host/pinned khớp token ID/message/selection/order/count; extra-arms-token-parity-comparison-01.json (P11-122).
## Một bước kế tiếp
- Chấm MMR gold152 khi terminal; delta>=1 mới audio, sau lượt R. Không chấm partial.
## Kết quả đã xác nhận
- P1 BEST main E5: Kaggle 27,405 vs 22,730 (+4,675), CI95 [-0,275;10,176], timeout 10→3, empty đúng 3→6/11.
- P2 cả 3 arm audio bị loại: BM25 +5,336 nhưng false-empty 12 vs 8; quota +5,007/CIlo -0,808; anchor +3,362/CIlo -2,489 (P11-112).
- Không có retrieval Kaggle hoặc submission mới; giữ E5 cho R5. R1 cũng đã dừng vì gold không qua cổng.
- P5 pipeline-02: submission 634 validate/SHA PASS, public 26,44; Docker build/CPU/tar PASS; GPU container/A30 chưa đo.
- Chỉ giữ một tar outputs/release/pipeline-02/pipeline-02-main-e5.tar; chưa có DriveDesktop để sao lưu.
- APFS clone cho đóng gói đã PASS 755 tests/Ruff/native clone; commit 5221bf0 (P11-117).
- P3 worker/scorer hỗ trợ MMR/reverse: 758 tests/Ruff, pinned CPU2 12 ToolEnv/12 actual calls PASS; commit fe279eb; PR7 vẫn draft (P11-118).
## Hàng đợi và nghiên cứu
- MMR scorer waiter11383: outputs/v11-p/mmr-terminal-score-waiter-01.json; chỉ chấm terminal152.
- Reverse: sau MMR; scorer+staging bắt buộc so thêm BM25 theo research14;759tests/RuffPASS (P11-126).
- P3 audio gate: delta>0, CIlo>-0,5, false-empty tăng<=2; CPU2/preflight4/source/quota/claim trước push; tối đa 2 run/biến thể.
- Kaggle giữ BEST khi gain>=2, timeout không tăng, empty đúng giảm<=2; một control + tối đa 3 arm.
- Research31 xong:434/3018token thiếu có thể ghép nếu bỏdấu,266nhóm từ nhậpnhằng; chưa đủ bằng chứng mởarm (P11-128).
- R14:04: smoke04PASS8/8rollout/41replaycalls; chuẩn bị3shard sinhdata. R7sửa32PASS,128/whole cònchờ;R5chưa train.
- 5 archive P cũ 0,294 GiB chờ lúc Mac rảnh và có recovery đã kiểm; không xóa khi đang giữ khóa (P11-121).
## Giới hạn
- Dev-B 2/6, validation 0/2; P6 khoảng 13–15/11. Chỉ train full khi đúng lệnh; watchdog30; tensor 5.321.691.648 PASS.
- Theo codex-v11-P.md, CHONG-QUEN-CONTEXT.md, disk-policy.md; không sửa R, output cũ, nộp portal hoặc kết thúc khi job còn chạy.
