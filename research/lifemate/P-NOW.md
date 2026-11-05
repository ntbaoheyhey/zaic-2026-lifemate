# P-NOW — v11 ACTIVE
- Repo zaic, nhánh codex/lifemate-autopilot; user_paused=false; đĩa 451 GiB, NORMAL.
- Chỉ một lịch A mỗi giờ ACTIVE, nối chat P hiện tại; D/L PAUSED (P11-061).
## Việc đang chạy
- MMR gold152 COMPLETE 14:33: delta+9.2481; advance-audio; falseempty7vs7 (P11-135).
- MMR audio152 RUNNING14:33;supervisor18109/worker18110;deadline16:28;R nhận lượt kế khi hoạtđộng(P11-136).
- P4repair COMPLETE13:49: gold+0,5263<1 nên loại; không audio (P11-123).
- Tokenizer MMR/reverse: 598 case host/pinned khớp token ID/message/selection/order/count; extra-arms-token-parity-comparison-01.json (P11-122).
## Một bước kế tiếp
- Chấm MMR audio terminal152; đạt delta>0/CIlo>-0,5/falseempty<=+2 mới P3Kaggle; không chấm partial.
## Kết quả đã xác nhận
- P1 BEST main E5: Kaggle 27,405 vs 22,730 (+4,675), CI95 [-0,275;10,176], timeout 10→3, empty đúng 3→6/11.
- P2 cả 3 arm audio bị loại: BM25 +5,336 nhưng false-empty 12 vs 8; quota +5,007/CIlo -0,808; anchor +3,362/CIlo -2,489 (P11-112).
- Không có retrieval Kaggle hoặc submission mới; giữ E5 cho R5. R1 cũng đã dừng vì gold không qua cổng.
- P5 pipeline-02: submission 634 validate/SHA PASS, public 26,44; Docker build/CPU/tar PASS; GPU container/A30 chưa đo.
- Chỉ giữ một tar outputs/release/pipeline-02/pipeline-02-main-e5.tar; chưa có DriveDesktop để sao lưu.
- APFS clone cho đóng gói đã PASS 755 tests/Ruff/native clone; commit 5221bf0 (P11-117).
- P3 worker/scorer hỗ trợ MMR/reverse: 758 tests/Ruff, pinned CPU2 12 ToolEnv/12 actual calls PASS; commit fe279eb; PR7 vẫn draft (P11-118).
## Hàng đợi và nghiên cứu
- MMR audio scorer waiter đã khởiđộng: mmr-audio-terminal-score-waiter-01.json; gold score đã ghi journal.
- Reverse sauMMR: launcher/scorer sẵn,cần soBM25+E5,đợiR;759tests/RuffPASS. Semantic heldout saureverse,chưa nạp(P11-132).
- P3 audio gate: delta>0, CIlo>-0,5, false-empty tăng<=2; CPU2/preflight4/source/quota/claim trước push; tối đa 2 run/biến thể.
- Kaggle giữ BEST khi gain>=2, timeout không tăng, empty đúng giảm<=2; một control + tối đa 3 arm.
- Research32 header:retriever117,65M;gói giảđịnh5,439B<6B;chưa nạp/đo model. Chuẩn bị heldout sauMMR/reverse(P11-131).
- Rchat gatewayERROR14:29,đã báo user retry;không Rworker local.3shard acc8/6/7 RUNNING kiểmtrực tiếp14:31;poll>=14:41(P11-134).
- 5 archive P cũ 0,294 GiB chờ lúc Mac rảnh và có recovery đã kiểm; không xóa khi đang giữ khóa (P11-121).
## Giới hạn
- Dev-B 2/6, validation 0/2; P6 khoảng 13–15/11. Chỉ train full khi đúng lệnh; watchdog30; tensor 5.321.691.648 PASS.
- Theo codex-v11-P.md, CHONG-QUEN-CONTEXT.md, disk-policy.md; không sửa R, output cũ, nộp portal hoặc kết thúc khi job còn chạy.
