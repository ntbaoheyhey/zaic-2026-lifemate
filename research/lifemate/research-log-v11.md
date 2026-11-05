# Research v11 — 05/11/2026

## P
Main E5 là BEST: Kaggle 27,405 so với 22,730, tăng 4,675; CI95 [−0,275; 10,176], timeout 10→3, empty đúng 3→6/11. Submission pipeline-02 đủ 634 mẫu, validate PASS, public 26,44; Docker build/CPU/tar PASS, còn GPU container/A30.

Ba hướng P2 audio đều bị loại: BM25 tăng 5,336 nhưng false-empty 8→12; quota tăng 5,007 nhưng CIlo −0,808; anchor tăng 3,362 nhưng CIlo −2,489. Repair P4 gold tăng 0,526, dưới cổng +1 nên dừng. Không điều chỉnh ngưỡng theo dev-A.

[Carbonell và Goldstein, 1998](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf) gợi ý xếp hạng vừa liên quan vừa đa dạng. MMR cố định + quota gold đạt 40,717 so với 31,469: tăng 9,248, CI95 [3,399; 15,438], false-empty 7/7. Nhóm sai tool đóng góp 5,092 điểm; so quota, 83 prompt giống nhau cho prediction giống, phần gain 2,083 nằm ở 69 prompt đổi. Đây là mô tả, không suy nhân quả. Audio terminal đạt 29,723 so với 23,863: tăng 5,860, CI95 [−0,061; 12,076], false-empty 10/8; đủ cổng P3.

Research35 đo 299 truy vấn heldout, 3 lượt, 2.691 lần gọi selector: MMR p95 13,90 ms và max 29,09 ms trên CPU Mac; danh sách chọn lặp lại chính xác. Không đổi thuật toán từ phép đo này, không suy latency CUDA/A30. Token parity MMR/reverse đạt 598 case qua hai phiên bản tokenizer; Docker dispatcher đã hỗ trợ cả hai, 760 unittest và Ruff PASS.

[Lu et al., 2022](https://aclanthology.org/2022.acl-long.556/) dẫn đến arm đảo thứ tự demo, chỉ chạy nếu MMR bị loại và sau lượt R; phải thắng thêm control BM25. [Wang et al., 2024](https://arxiv.org/abs/2402.05672) dẫn đến thử retriever ngữ nghĩa 117,65M: đã khóa thiết kế heldout sau MMR/reverse, chưa nạp model. Tổng tensor dự kiến 5,439B chỉ là kiểm tính khả thi.

Research36: lợi thế MMR giảm 3,388 điểm khi chuyển gold→audio; 41 mẫu giữ nguyên demo góp −2,116. Research37 audio: nhóm sai tool đóng góp +4,950; 5 mẫu trước đúng nay sai làm mất 3,289 điểm. Còn 40 lỗi tool, 36 argument, 10 false-empty theo taxonomy cố định; đây là mô tả, không suy nguyên nhân hay chỉnh theo dev-A.

P3 E5/MMR152 đã push private một lần lúc 15:19 lên acc5: CPU2 đúng pip, preflight4, privacy, quota và nguồn model PASS. Bước tiếp: theo dõi cách ≥10 phút, chỉ tải/chấm sau terminal, giữ theo gain≥2/timeout không tăng/empty đúng giảm≤2. R giữ lượt Mac để gỡ cổng số học tiny32; giữ E5 cho R5 tới khi Kaggle xác nhận. Research38 không thấy literal demo-only trong 41 string mismatch, chưa có bằng chứng lỗi do chép demo. Đường public theo đúng nhánh đã giữ hoàn tất: 766 unittest/Ruff và 44 test trong container ghim PASS, preflight4 PASS (P11-157). Chưa có gain Kaggle mới sau P1.

Research39: 26/60 tên tool bị bỏ sót đã có trong demo; coverage không đủ giải thích lỗi. Research40/41: 9 timestamp đều sai thời điểm; 3 nguồn/3 field bị đổi cue thời gian qua ASR, 3 nguồn/6 field giữ cue, clock giữ đủ 6/6; có 1 lỗi báo thức lan từ giờ lịch sai. [Chang & Manning, 2012](https://aclanthology.org/L12-1122/) gợi ý kiểm riêng mốc tham chiếu và phép tính. Bước nghiên cứu tiếp: audit coverage thời gian trên train, không đưa dev-A vào train; chưa có gain mới.

Research42 train-only: mix R5 phủ 173/221 nguồn có target thời gian; 48 nguồn thiếu đều vắng từ main input, 43 có ít nhất một trajectory R4 quá dài. Chưa đổi recipe hay suy gain; đã bàn giao số đo cho R. R vừa báo CUDA probe qua cổng số học đủ 8.068 token, chuẩn bị pilot32 microbatch/8update cùng control E5 heldout150; chưa có điểm pilot. P đã chuẩn bị helper đề xuất BEST sau terminal, chưa áp dụng.

## R
Chờ R cập nhật mục riêng.
