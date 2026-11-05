# Research v11 — 05/11/2026

## P
Main E5 là BEST: Kaggle 27,405 so với 22,730, tăng 4,675; CI95 [−0,275; 10,176], timeout 10→3, empty đúng 3→6/11. Submission pipeline-02 đủ 634 mẫu, validate PASS, public 26,44; Docker build/CPU/tar PASS, còn GPU container/A30.

Ba hướng P2 audio đều bị loại: BM25 tăng 5,336 nhưng false-empty 8→12; quota tăng 5,007 nhưng CIlo −0,808; anchor tăng 3,362 nhưng CIlo −2,489. Repair P4 gold tăng 0,526, dưới cổng +1 nên dừng. Không điều chỉnh ngưỡng theo dev-A.

[Carbonell và Goldstein, 1998](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf) gợi ý xếp hạng vừa liên quan vừa đa dạng. MMR cố định + quota gold đạt 40,717 so với 31,469: tăng 9,248, CI95 [3,399; 15,438], false-empty 7/7. Nhóm sai tool đóng góp 5,092 điểm; so quota, 83 prompt giống nhau cho prediction giống, phần gain 2,083 nằm ở 69 prompt đổi. Đây là mô tả, không suy nhân quả. Audio đang chạy từ 14:33; chỉ chấm đủ 152.

Research35 đo 299 truy vấn heldout, 3 lượt, 2.691 lần gọi selector: MMR p95 13,90 ms và max 29,09 ms trên CPU Mac; danh sách chọn lặp lại chính xác. Không đổi thuật toán từ phép đo này, không suy latency CUDA/A30. Token parity MMR/reverse đạt 598 case qua hai phiên bản tokenizer; Docker dispatcher đã hỗ trợ cả hai, 760 unittest và Ruff PASS.

[Lu et al., 2022](https://aclanthology.org/2022.acl-long.556/) dẫn đến arm đảo thứ tự demo, chỉ chạy nếu MMR bị loại và sau lượt R; phải thắng thêm control BM25. [Wang et al., 2024](https://arxiv.org/abs/2402.05672) dẫn đến thử retriever ngữ nghĩa 117,65M: đã khóa thiết kế heldout sau MMR/reverse, chưa nạp model. Tổng tensor dự kiến 5,439B chỉ là kiểm tính khả thi.

Bước tiếp: chấm MMR audio terminal; đạt cổng mới P3 Kaggle. Acc5 đã kiểm 23,53h quota, 48 notebook terminal và hash hai nguồn model; vẫn cần CPU2/preflight4 của gói cuối, kiểm lại tài khoản và claim. R đã hoạt động lại trong chat mới, nhận lượt Mac kế; giữ E5 cho pilot R5 tới khi có bằng chứng Kaggle. Nguồn và kết quả chi tiết: P-FINDINGS tới P11-144. Không có gain Kaggle mới sau P1.

## R
Chờ R cập nhật mục riêng.
