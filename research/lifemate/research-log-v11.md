# Research v11 — 05/11/2026

## P
P1 đã nâng mainE5: Kaggle27,405 vs22,730; empty đúng3→6/11; timeout10→3; CI95[-0,27;10,18]. Merge train và697tests+RuffPASS.
BM25base tăng audio7,65 nhưng falseempty+15: đang thử BM25 trên main. Zhao et al.2021 (https://proceedings.mlr.press/v139/zhao21c.html) cho thấy demo/order ảnh hưởng bias; Rubin et al.2022 (https://aclanthology.org/2022.naacl-main.191/) hỗ trợ retrieval demo. Không nguồn nào chứng minh stopping bias trong LifeMate.
Thí nghiệm sinh ra: P2quota-call đã được yêu cầu, đảm bảo≤1demoempty trong ví dụ thực sự fit token; ngưỡng ngoại lệ chọn train-heldout. Control mainE5; gold≥+1 mớiaudio; chỉ gửiKaggle khi gain/CI/emptyđạt.
CPU trace audit:24/32falseemptyBM25audio xuất hiện với≤1demoempty (10khôngempty,14một);quota chỉ trực tiếp đổi8/32, chưa chứng minh nguyên nhân. Calheldout150 khôngngưỡngđạtsupport5/precision.9→tắt ngoại lệ. Codequota/anchorPASS; BM25main gold37,45 vs31,47(+5,98;CI[0,05;11,99]),falseempty7→10; chuyển audio sau lượtR1. Pipeline02 đủ62filehashV2, build/CPU2/tarSHA PASS; BESTchỉKaggle.

Min et al.2022 (https://aclanthology.org/2022.emnlp-main.759/) tách label-space/input-distribution/format trong classification; chưa chứng minh EOS/tool-use. P2anchor là phép thử đã khóa; bổ sung CPU train-heldout coverage để giải thích, không chọn ngưỡng dev. Notebook02 tái dùng S634: kiểm lại PASS cùngSHA,705tests+Ruff; Docker build+structural/tarSHA PASS, giữ1tar local vì chưa có DriveDesktop mount. CPU trainheldout150: demo/tool recall E5 38,0%,BM25 71,7%,quota72,4%,anchor72,9%; chỉ mô tả coverage, không phải điểm agent.

ToolLLM (Qin et al.,2023, https://arxiv.org/abs/2307.16789) dùng retriever chọn API: hỗ trợ hướng R1 cho42lỗi wrongtool, không chứng minh classifier24. R1 heldout phủ410/421tool, đủtoànbộtool ở93,84%mẫucócall; auditCPU táihiện:9mẫumất11tool(8write/3read); cần agentgain, không suy từ recall ra điểm.

BM25main hậu kiểm: wrongtoolgroup+3,78đ,arg+2,41đ,nhómcorrect−2,89đ;9/10falseemptycó≤1demoempty. Nhãnheuristic chỉmôtả, khôngkếtluậncausal; giữnguyênquota/anchor và audio gate.

Exactdemoargumentaudit:BM25chỉ2/35wrongarg(3/46leaf)trùngdemo,E5 1/32(1/47);IDs/enum cóthểtrùngngẫunhiên, chưabằngchứngcopy rộng;khôngthêmarm.

CPU ASR-stability táihiện456trace;BM25 đổi sets86/152,toolcoverage216→205/318;anchor220→214/318. Rubin2022 hỗtrợ nhạycảm với demo, không chứngminh ASRcausality; không thêmarm, giữP2 đãkhóa.

## R
Chờ R cập nhật mục riêng.
