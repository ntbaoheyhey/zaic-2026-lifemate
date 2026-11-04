# Research v11 — 05/11/2026

## P
P1 đã nâng mainE5: Kaggle27,405 vs22,730; empty đúng3→6/11; timeout10→3; CI95[-0,27;10,18]. Merge train và697tests+RuffPASS.
BM25base tăng audio7,65 nhưng falseempty+15: đang thử BM25 trên main. Zhao et al.2021 (https://proceedings.mlr.press/v139/zhao21c.html) cho thấy demo/order ảnh hưởng bias; Rubin et al.2022 (https://aclanthology.org/2022.naacl-main.191/) hỗ trợ retrieval demo. Không nguồn nào chứng minh stopping bias trong LifeMate.
Thí nghiệm sinh ra: P2quota-call đã được yêu cầu, đảm bảo≤1demoempty trong ví dụ thực sự fit token; ngưỡng ngoại lệ chọn train-heldout. Control mainE5; gold≥+1 mớiaudio; chỉ gửiKaggle khi gain/CI/emptyđạt.
Tiếp: BM25gold152 đang chạy; chuẩn bị quota và1E5, giữ BEST theoKaggle.

## R
Chờ R cập nhật mục riêng.
