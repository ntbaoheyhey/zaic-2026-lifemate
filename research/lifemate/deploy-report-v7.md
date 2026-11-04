# Báo cáo Phiên C v7.2 — 04/11/2026

Đã tiếp tục phiên C theo người dùng, lịch C ACTIVE. Fs1024 ASR2 smoke20 đã COMPLETE và kiểm provenance, nhưng có3timeout nên không gửi full152.

Đã áp dụng acc1–acc7, giữ chỗ dùng chung và gửi fs1024 smoke20 trên acc5 theo claim.

| Hạng mục | Kết quả |
|---|---|
| Tài khoản | Token/CLI/quota cả7 đã kiểm; acc6/acc7 được chuẩn hoá đường dẫn local. |
| Acc7 | CPU/GPU smoke B COMPLETE;2×Tesla T4 và Internet PASS. |
| Acc6 | CPU PASS; GPU ERROR do thiếu nvidia-smi dù yêu cầu T4×2; unavailable tới khi recheck đạt. |
| Claims | Tối đa3account/phiên, mkdir lock+atomic update; không thấy job chạy thiếu claim ở lần đối chiếu29mục. |
| FS1024 | s20-02 COMPLETE: điểm16,166667;3/20timeout,0lỗi,P9530,276s. Full152 bị chặn vì smoke chưa đạt. |
| Nguồn | Dựng lại đúng frozen package bằng ASR2 weight hash301ea95a… từ kernel B; upload68MB không weights. |
| Kiểm tra | 562 unittest, Ruff và preflight4 smoke/full PASS; không model run trên Mac. |
| Public/Docker | Trial634 vẫn do A quản lý; image cuối chờ gate152 đúng BEST. |

BEST giữ nguyên. Acc6 cần người dùng kiểm xác minh điện thoại/quyền GPU; các notebook/dataset
mới phải Share group Zalo AI Challenge 2026 quyền xem và giữ private. C không tạo trùng smoke B.

Quota acc5 sau smoke còn27,23giờ; dùng0,32giờ theo CLI (làm tròn0,01giờ). Giữ BEST. Control A152 đã COMPLETE:22,730263điểm,10timeout,0lỗi,P9530,267giây; cổng CUDA chưa đạt. C chỉ dùng lại output A, không chạy trùng hoặc đổi claim/state của A.
