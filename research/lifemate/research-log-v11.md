# Research v11 — 05/11/2026

## P
Main E5 là BEST: Kaggle27,405 vs22,730, Δ+4,675; CI95[−0,275;10,176], timeout10→3, empty đúng3→6/11. Pipeline02/634 validatePASS, public26,44; Docker CPU/build/tarPASS, chưa A30/GPUcontainer.

BM25main audio29,199 vs23,863 nhưng false-empty8→12: loại. Quota audio28,870, Δ+5,007, CIlo−0,808: loại. Anchor gold37,333 vs31,469, Δ+5,864, CI[0,248;11,719], falseempty9vs7:qua; audio đangchạy sauR7first-arm. BEST chỉ đổi theo Kaggle.

[Rubin2022](https://aclanthology.org/2022.naacl-main.191/) gợi ý kiểm lựa chọn ví dụ. Audit quota:133gold/131audio prompt không đổi cho output giống;19/21prompt đổi giải thích toàn bộ delta soBM25. False-empty còn chủ yếu dừng ngay. Anchor CPU tăng coverage nhưng thêm176/160 tên tool ngoài mục tiêu; chưa biết gain agent.

[MMR1998](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf)+quota tăng coverage heldout311/285, nhưng vẫn thêm34/35 tên tool ngoài mục tiêu soquota. Char4/request-only/MMRthuần bị loại CPU. [Lu2022](https://aclanthology.org/2022.acl-long.556/) gợi ý kiểm thứ tự demo; wrapper đảo đã giữ nguyên selection/token. Thử agent MMR rồi reverse sau P2/P3/P4.

Kiểm cấu trúc train/deploy:2450 completion khớp offset/count,803prompt khớp byte/token. Research23:598case quota/anchor khớp cả tokenID xuyên host5.22.1/0.23.3 và pinned5.13.0/0.22.2. Không suy chất lượng CUDA; CPU2/preflight4 vẫn cần trên payload cuối.

Frozen repair chỉ chạm1gold/2audio trong615parsed proposals; trần có điều kiện0,658/0,877đ nếu cácmẫu khácgiữnguyên. Một lỗi parser audio được retry đúng cấu trúc; chưa đảm bảo ngữ nghĩa. P4 live vẫn giữ lịch. MainT4 có3timeout nhưng thiếu timing từng khâu; trần cứu riêng3mẫu1,974đ, không phải gain thực.

Bước tiếp: chấm anchor audio sau COMPLETE152, nhường R; giữ E5 cho R5 tới khi Kaggle giữ prompt khác. R3 đạt41/256=16,02% là cổng mở rộng dữ liệu, chưa phải gain model; pilot chọn bằng heldout150 CIlo>0, trainfull cần đúng lệnh người dùng. Bằng chứng chi tiết: P-FINDINGS tớiP11-101.

[Gupta2023](https://aclanthology.org/2023.findings-emnlp.930/) gợi ý kiểm coverage. Biến thể riêng clf24 xếp demo, giữschema, giảmofftarget14/20 nhưnggoldcoverage305→304:loạiCPU theo cổng đãkhóa; không thêm jobmodel.

OracleCPU chỉheldout:top32quota cótrần389/421gold,375/416cachedASR với≤3demo nếu bỏtokenbudget; actual305/276. Pool thiếu32/41toolinstances. Đây là trầncoverage lỏng, không phải gainagent hay demo khảthi; không sinharmmới.

Anchor gold theo taxonomy cố định: nhóm sai tool đóng góp +3,272đ, sai argument +2,961đ; 7 mẫu từng hoàn toàn đúng bị giảm, đóng góp −3,553đ. Số hoàn toàn đúng 37→43; false-empty mới3/cứu1 nhưng mẫu được cứu vẫn 0đ. Đây là mô tả gold, không chứng minh nguyên nhân hay gain audio (P11-104).

## R
Chờ R cập nhật mục riêng.
