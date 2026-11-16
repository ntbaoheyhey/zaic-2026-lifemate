# Deployment candidate — chưa xác minh GPU/BTC

1. Đây là snapshot cấu hình best lúc chuẩn bị, chưa phải ứng viên cuối; không tự nộp portal hoặc chia sẻ công khai.
2. Kiểm package.json và model pins; package có code, checkpoint hợp lệ và bank train-only nếu bật few-shot; không có test data, environment, prediction hay credential.
3. Build trên máy có Docker: docker build --platform linux/amd64 -t lifemate-candidate .
4. Image dùng base Python đã pin digest và dependency cố định. Cần NVIDIA CUDA để chạy model; Mac chỉ kiểm build/CPU, không chứng minh A30.
5. Theo contract BTC, mount input vào đúng vị trí và chạy hoàn toàn offline. LIFEMATE_DATA_ROOT trỏ input; output là result/submission.jsonl.
6. EntryPoint nhận public_test/private_test dạng flat hoặc nested; không copy/open environment, chỉ tạo alias thư mục và dùng một ToolEnv/mẫu.
7. Giữ toàn bộ result/run/summary/watchdog. Không tự retry public/private; hash chưa biết sau timeout không được bịa. Cần đối chiếu scorer/schema BTC cho failure rows.
8. Chỉ sau số CUDA, quality gates và validation mới đóng gói image/checksum cuối; người dùng tự nộp. Docker này không chứa adapter vì current snapshot chưa fine-tune thành công.
