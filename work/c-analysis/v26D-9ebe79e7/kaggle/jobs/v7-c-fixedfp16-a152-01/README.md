# C5 explicit FP16 152 — đã soạn, chưa push

Dùng acc3 sau khi C2 exact-cache đủ152 qua cổng và BEST không đổi. Nếu C2 trượt, giữ bản này chưa chạy và xử lý nguyên nhân trước.
Tái dùng dataset private của v7-c-fixedfp16-s2-02; chỉ thay số mẫu2 thành152 và trần phiên3 giờ. Preflight bốn bố cục trước push.
Không thay source/model/controller/watchdog30. Đây là bước xác minh FP16 trước Docker, chưa phải phép đo release entrypoint.
