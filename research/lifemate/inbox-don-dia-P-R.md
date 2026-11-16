# Mục INBOX về đĩa cho P và R (04/11/2026 19:05 VN)

## Cho P — thêm lên đầu `research/lifemate/INBOX-P.md`

## [mới] 04/11/2026 19:05 VN — dọn đĩa lượt 2 (việc chèn) + luật dung lượng thống nhất
1. **Việc chèn, làm ngay ở lượt này:** đọc `research/lifemate/codex-cleanup-v2.md` và làm theo. Trước khi bắt đầu, tạo khoá `outputs/handoff/disk-cleanup.lockdir`; xoá khoá khi xong. Trong lúc dọn không chạy model. Job Kaggle đang chạy vẫn để chạy. Mục tiêu: còn trống ≥ 450 GB. Thứ không lấy lại được từ HF hoặc Kaggle thì sao lưu lên Google Drive của người dùng trước khi xoá. Việc này là sao lưu, không phải nộp BTC, nên được phép.
2. **Từ lượt sau:** áp dụng `research/lifemate/disk-policy.md`, là **bộ luật đĩa duy nhất**. Ngưỡng giống mục 3 của v8.2: dưới 120 GB trống thì không bắt đầu job mới, dưới 60 GB thì dừng. Có thêm một mức: dưới 200 GB thì dọn trước khi ghi thứ gì lớn hơn 5 GB. Chỗ nào khác v8.2 thì theo `disk-policy.md`. P sở hữu và commit file này, và viết `scripts/disk_guard.py`.
3. Chép tóm tắt 3 dòng vào `P-NOW.md`.

## Cho R — thêm lên đầu `.worktrees/train/research/lifemate/INBOX-R.md`

## [mới] 04/11/2026 19:05 VN — luật dung lượng thống nhất + khoá dọn của P
1. Từ giờ áp dụng `research/lifemate/disk-policy.md` (bản ở repo chính, `../../research/lifemate/disk-policy.md` tính từ worktree). Đây là **bộ luật đĩa duy nhất**. Ngưỡng giống mục 3 của v8.2: dưới 120 GB trống thì không bắt đầu job mới, dưới 60 GB thì dừng. Có thêm một mức: dưới 200 GB thì dọn trước khi ghi thứ gì lớn hơn 5 GB.
2. Khi `outputs/handoff/disk-cleanup.lockdir` còn tồn tại, nghĩa là P đang dọn: không ghi gì lớn hơn 1 GB, không xoá gì, không chạy job model trên Mac. Trong lúc chờ thì làm việc khác (theo dõi Kaggle, viết code). Job Kaggle cứ chạy tiếp.
3. Phần việc của R: dọn model ứng viên đã bị loại và file staging của các job Kaggle do R chạy, theo mục 2–3 của `disk-policy.md`. Không đụng `release/` hay Docker.
4. Chép tóm tắt 3 dòng vào file NOW hoặc HANDOFF của R.
