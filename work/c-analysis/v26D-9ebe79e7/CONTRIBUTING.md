# Cách nhóm phối hợp

## Trao đổi

- **Discussions:** câu hỏi chung, ý tưởng, lựa chọn model, quyết định kiến trúc. Khi thống nhất, ghi ngắn gọn quyết định và lý do trong thread; tạo Issue nếu cần triển khai.
- **Issues:** mỗi việc có mục tiêu, người phụ trách, tiêu chí hoàn thành và cập nhật tiến độ. Nhận việc bằng cách tự assign để tránh làm trùng.
- **Pull requests:** thảo luận thay đổi code cụ thể; liên kết Issue bằng `Closes #số` khi hoàn thành.

Khi cập nhật công việc, dùng ba dòng: **Đã làm / Tiếp theo / Đang vướng**. Không cần báo cáo dài nếu không có thay đổi đáng kể.

## Vai trò ban đầu

| Mảng | Bàn giao chính | Người phụ trách |
|---|---|---|
| ASR | Transcript, lỗi slot quan trọng, latency có history | Chưa phân công |
| Agent | Schema động, history, tool loop, missing info | Chưa phân công |
| Evaluation và Docker | Holdout, scorer, phân tích lỗi, chạy offline | Chưa phân công |

Phân công theo module; mỗi thay đổi lớn nên được một bạn khác review. Xem [hướng dẫn cùng phát triển](docs/COLLABORATION.md) để clone nhánh tích hợp hiện tại và chạy test.

## Làm việc với Git

1. Fetch nhánh `codex/lifemate-autopilot`, tạo branch riêng từ đó; ví dụ `codex/lifemate-ten-asr`.
2. Chỉ làm phần việc thuộc Issue; giữ commit nhỏ và mô tả rõ.
3. Mở draft PR vào `codex/lifemate-autopilot` sớm nếu cần đồng đội góp ý; không push trực tiếp lên nhánh này.
4. Ghi cách kiểm tra và kết quả thực tế trong PR. Không gọi replay gold là model accuracy.
5. Sau review, người phụ trách tích hợp thay đổi bằng merge commit, giữ lịch sử thí nghiệm. Không merge `main`, force-push hoặc tự xóa nhánh người khác.

Đây là quy ước phối hợp của nhóm, không phải branch protection đã được thiết lập trên server.

## Ghi thí nghiệm

Dùng Issue template **Thí nghiệm**. Ghi commit, model/checkpoint revision, dataset version, holdout, cấu hình decoding/context, hardware, metric và latency. So sánh trên cùng holdout; không dùng nhãn public/private để train/tune.

Chia sẻ số liệu tổng hợp và ví dụ đã tự tạo hoặc loại thông tin riêng tư. Dữ liệu thi, raw audio/state, weights và secrets giữ ở nơi lưu trữ được nhóm/BTC cho phép, không commit vào Git.

## Hoàn thành một việc

Tiêu chí Issue đã đạt, hướng dẫn chạy đủ để đồng đội tái lập và kết quả có giới hạn rõ ràng. Nếu còn thiếu evaluator chính thức hoặc chưa thử trên A30, ghi rõ thay vì coi là đã xác minh.
