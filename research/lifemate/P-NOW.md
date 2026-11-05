# P-NOW — v11 ACTIVE
- Repo zaic, nhánh codex/lifemate-autopilot; user_paused=false; đĩa439GiB, NORMAL.
- Một lịch P mỗi giờ ACTIVE; D/L và các lịch P cũ PAUSED.
## Việc đang chạy
- P3 v11-p-retrieval-a152-01 acc5: E5+MMR152/arm;RUNNING 16:50:08;poll>=17:00:08;budget4h.
- Monitor session81123/PID37624; scripts outputs/v11-p/p3-monitor-01.local.py; Dataset private65MB ready; CPU2 đúng pip:4ToolEnv/4calls PASS; preflight4/privacy PASS(P11-149).
- Mac R đang chạy controlE5 heldout150 từ16:32;deadline17:30;P không tranh khóa. CUDAprobeR đãPASS, pilotđangchuẩn bị.
## Một bước kế tiếp
- Monitor37624 tự poll>=10phút; terminalreview rồi p3-promote-01.local.py chỉ khi đạt; publicCPU2 thực2input/4calls PASS(P11-170);chưa đổiBEST.
## Kết quả đã xác nhận
- MMR gold152:40,717 vs31,469; delta+9,248; CI[3,399;15,438]; falseempty7/7(P11-135).
- MMR audio152:29,723 vs23,863; delta+5,860; CI[-0,061;12,076]; falseempty10/8; đủ cổng P3(P11-147).
- Audio đã terminal/chấm/ghi1journal; outputs/v11-p/v11-p-main-mmrquota-audio152-01.score.json.
- P1 BEST E5 Kaggle27,405 vs22,730; delta+4,675,CI[-0,275;10,176],timeout10→3,emptyđúng3→6/11.
- P2 BM25/quota/anchor bịloại audio; P4repair gold+0,526<1 dừng. R1 không qua gold.
- Pipeline02:submission634 validate/SHA PASS,public26,44;Docker build/CPU/tar PASS,còn GPUcontainer/A30.
- P5:2shard317;fallback acc5tuần tự sauP3. acc1–4reserved0 nhưng unknown chưa rõ;không claim(P11-171). Tar pipeline02 giữ,chưaDriveDesktop.
- Không có Kagglegain/submission mới sauP1. Giữ E5 choR5 tới khi Kaggle giữ MMR.
## Hàng đợi và nghiên cứu
- Research43 xong:pilot32có6temporalpair/4fieldtypes,khôngsuygain/đổirecipe(P11-174). Research41:3/6nguồn bịđổi cueASR(3field),3giữcue(6field);clock6/6;1lỗilantruyền(P11-164). Research42:train221time, mix173;48thiếu,43cóR4overlong(P11-166);Research40:9ISO sai thờiđiểm.
- P3 giữ khi gain>=2,timeout không tăng,emptyđúng giảm<=2; tối đa2run/arm; chỉ chấm terminal.
- Research37:audio wrongtool góp+4,950đ;5đúng→sai mất3,289đ;residual40tool/36argument(P11-152). Research36:gold→audio giảm3,388đ;41selectionkhôngđổi góp-2,116;111đổi góp-1,272;không suy nguyênnhân(P11-148).
- Research38:3/41string trùngdemo đều có ngữcảnhthật;chưa cóbằngchứng copying(P11-155). Research35:MMRranking p95 13,90ms hostCPU; không suyCUDA. Research34 gold wrongtool góp+5,092đ.
- Reverse chỉ sauMMR bịloại và lượtR; phải thắngBM25+E5. Semantic117,65M heldout sauMMR/reverse, chưa nạp.
- 760tests/Ruff/pinnedPASS cho dispatchMMR/reverse;598case tokenparityPASS;19Maccores không đổi.
- Ractive:3shard RUNNING16:25;CUDAprobe02verified;Rchuẩnbịheldout150E5/controlvàCUDApilot;MacRnext reaffirmed.
- V2stateP cũ đãđốisoát COMPLETE(P11-172); giữrunhash/chấmD.5archiveP0,294GiB chờRnhảkhóa vàkiểmphụchồi;chưaxoá.
## Giới hạn
- Dev-B2/6,validation0/2;P6 khoảng13–15/11;trainfull chỉ khi đúnglệnh;watchdog30;tensor5.321.691.648 PASS.
- Theo codex-v11-P.md,CHONG-QUEN-CONTEXT.md,disk-policy.md; không sửa R/outputcũ/nộpportal/kếtthúc khi job chạy.
