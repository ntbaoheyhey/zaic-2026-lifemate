# Kết quả dọn dung lượng Mac
Trống 365.62 → 365.84 GiB; tăng thực 0.24 GB.

| Nhóm | Đã loại bỏ theo du (GB) |
|---|---:|
| zaic/models | 0.00 |
| zaic/outputs | 0.00 |
| venv | 0.00 |
| HF cache | 14.73 |
| Codex worktrees | 1.10 |
| Docker | 0.00 |
| cache khác | 0.00 |

Tổng 15.83 GB theo du; APFS và hoạt động hệ thống ảnh hưởng chênh lệch df.

Tất cả kiểm tra sau dọn PASS. Chỉ dùng lệnh native cho HF và worktree; không có thư mục quarantine.
Giữ model/release cũ do PROTECTED; tar PIPELINE-01 chờ upload; các job/results chưa thu được giữ.
Khôi phục đúng revision/commit: xem plan.tsv. Bàn giao: outputs/handoff/cleanup-2026-11-04.md.
Tier3:42 thư mục taskbar-hero,4,93GB node_modules; chưa đủ điều kiện >3ngày. Chưa xóa.

Số đo df cuối lúc14:59 VN; số trống từng cao hơn ngay sau xóa rồi giảm. Không có snapshot APFS hoặc file đã xóa ≥200MB còn mở; Docker.raw gần như không đổi. Không xác định chắc phần chênh lệch do APFS hay hoạt động hệ thống.
