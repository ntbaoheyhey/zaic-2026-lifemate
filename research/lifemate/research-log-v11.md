# Research v11 — 05/11/2026

## P
Main E5 là BEST: Kaggle27,405 vs22,730, Δ+4,675; CI95[−0,275;10,176], timeout10→3, empty đúng3→6/11. Pipeline02/634 validatePASS, public26,44; Docker CPU/build/tarPASS, chưa GPUcontainer/A30.

BM25 audio29,199 vs23,863 nhưng false-empty8→12: loại. Quota audio28,870, Δ+5,007, CIlo−0,808: loại. Anchor gold37,333 vs31,469, Δ+5,864, CI[0,248;11,719], falseempty9vs7: qua; audio27,226vs23,863, Δ+3,362 nhưngCIlo−2,489: loại. BEST chỉ đổi theo Kaggle.

[Rubin2022](https://aclanthology.org/2022.naacl-main.191/) gợi ý kiểm lựa chọn ví dụ. Audit quota:131audio prompt không đổi cho output giống;21prompt đổi giải thích delta soBM25. [Gupta2023](https://aclanthology.org/2023.findings-emnlp.930/) gợi ý coverage: clf-rerank giảm tool ngoài mục tiêu nhưng mất gold coverage nên loạiCPU. Oracle heldout trong pool có trần389/421gold,375/416ASR khi bỏtokenbudget; đây không phải gainagent.

[MMR1998](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf)+quota đạt coverage311/285heldout nhưng thêm34/35tool ngoài mục tiêu. [Lu2022](https://aclanthology.org/2022.acl-long.556/) gợi ý thử thứ tự demo; wrapper đảo giữ nguyên selection/token. MMR gold terminal40,717vs31,469, Δ+9,248,CI[3,399;15,438],falseempty7vs7,0timeout: qua; audio đang chạy14:33. Reverse tiếp theo nếuMMRloại.

Anchor gold: nhóm sai tool đóng góp+3,272đ, sai argument+2,961đ;7mẫu từng đúng giảm−3,553đ. Coverage tên tool tăng128→220/318 nhưng còn31mẫu wrong-tool:40tên cần màkhôngsinh,17đãcótrongdemo;12/40tên sinh sai trùngdemo. [Li2024](https://aclanthology.org/2024.findings-acl.430/) gợi ý kiểm nhậpnhằng nhưng audit argument không đủ bằng chứng sửa lỗi chép demo. Đây là liên hệ mô tả, không suy nguyên nhân; không mở arm mới.

Kiểm train/deploy:2450completion khớp offset/count;803prompt khớp byte/token;598case quota/anchor khớp tokenID/messages/selection/count xuyên host và pinned runtime. Submission dispatcher dùng chung worker P3, public/Docker khóa arm;758tests/RuffPASS;CPU2thêmMMR/reverse12callsPASS. Frozen repair live gold chỉ tăng+0,5263 ở1/152mẫu, dưới cổng+1 nên loại; không audio. Không suy chất lượng từ CPU hoặc trần sửa lỗi.

Falseempty: cả3arm audio cùng cứu2/8mẫu E5 sang đúnghoàntoàn,6mẫu cònrỗng; lại sinh6/4/3lỗirỗngmới. Đây là mô tả, không hướng dẫn train trên dev-A.

Bước tiếp: P2/P4 đãloại; chấm MMR audio terminal152 rồi xác nhậnKaggle nếuqua. Rchatgatewayerror,3job sinhdata vẫnRUNNING kiểm14:31; P dùngMactrống saukiểm Rinactive, R giữlượt kế khi hoạtđộng. Reverse chỉ được giữ khi thắng thêmBM25 theo kế hoạch; scorer/staging đã siết,759testsPASS. Giữ E5 choR5 tới khi Kaggle giữ prompt khác. R3=41/256=16,02% chỉ là cổng mởrộng dữliệu; pilot cần heldout150 CIlo>0, trainfull cần đúng lệnh. Research31: bỏdấu chỉ ghép được434/3018token thiếu trong149heldout cachedASR và tạo266nhóm từ nhậpnhằng; không mởarm mới. [Unicode2026](https://www.unicode.org/reports/tr15/tr15-58.html) chỉ xác nhận phép phân rã, không chứng minh lợi ích bỏdấu. Bằng chứng: P-FINDINGS tớiP11-136. [Wang2024](https://arxiv.org/abs/2402.05672): retriever ngữ nghĩa nhỏ117,65M,header thực cho tổnggói giảđịnh5,439B<6B; chưa đo model/latency. Research33 đãkhóa thửheldout soquota sauMMR/reverse: chỉđổi ranking, giữbudget/quota; cần tăngcoverage audio,không giảmgold hoặc tăngnhiễu/empty/selectionchurn. Không có gainagent mới.

## R
Chờ R cập nhật mục riêng.
