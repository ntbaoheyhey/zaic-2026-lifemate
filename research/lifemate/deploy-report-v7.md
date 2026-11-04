# Báo cáo Phiên C v7.2 — 04/11/2026

Tạm dừng theo người dùng lúc 2026-11-04T10:45:03+07:00: phiên C và lịch C PAUSED. Giữ nguyên job fs1024 acc5 cùng claim đang chạy; không gửi job mới hoặc tự kiểm tiếp cho tới khi được cho tiếp tục.

Đã áp dụng acc1–acc7, giữ chỗ dùng chung và gửi fs1024 smoke20 trên acc5 theo claim.

| Hạng mục | Kết quả |
|---|---|
| Tài khoản | Token/CLI/quota cả7 đã kiểm; acc6/acc7 được chuẩn hoá đường dẫn local. |
| Acc7 | CPU/GPU smoke B COMPLETE;2×Tesla T4 và Internet PASS. |
| Acc6 | CPU PASS; GPU ERROR do thiếu nvidia-smi dù yêu cầu T4×2; unavailable tới khi recheck đạt. |
| Claims | Tối đa3account/phiên, mkdir lock+atomic update; không thấy job chạy thiếu claim ở lần đối chiếu29mục. |
| FS1024 | s20-02 private RUNNING acc5 lúc10:36; full152-02 đã preflight4, chưa push. |
| Nguồn | Dựng lại đúng frozen package bằng ASR2 weight hash301ea95a… từ kernel B; upload68MB không weights. |
| Kiểm tra | 562 unittest, Ruff và preflight4 smoke/full PASS; không model run trên Mac. |
| Public/Docker | Trial634 vẫn do A quản lý; image cuối chờ gate152 đúng BEST. |

BEST giữ nguyên. Acc6 cần người dùng kiểm xác minh điện thoại/quyền GPU; các notebook/dataset
mới phải Share group Zalo AI Challenge 2026 quyền xem và giữ private. C không tạo trùng smoke B.
