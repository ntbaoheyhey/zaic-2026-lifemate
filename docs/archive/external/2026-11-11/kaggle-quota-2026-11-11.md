# Quota Kaggle — 17 tài khoản

Kiểm tra lúc **23:21 ngày 11/11/2026**, giờ Việt Nam. Token mới khớp **acc17** đã đăng ký; T4×2, CUDA và Internet đều đạt. Đối chiếu chính xác token và xác thực lại lúc **01:29 ngày 12/11**: acc17 còn **29,99 giờ**, chưa giữ chỗ cho job nào.

| Tài khoản | Giờ GPU còn theo API | Ghi chú |
|---|---:|---|
| acc1 | 2.42 |  |
| acc2 | 1.45 |  |
| acc3 | 1.21 |  |
| acc4 | 1.13 |  |
| acc5 | 3.01 |  |
| acc6 | 0.00 | Hết quota |
| acc7 | 2.15 |  |
| acc8 | 0.00 | Hết quota |
| acc9 | 8.53 |  |
| acc10 | 7.36 |  |
| acc11 | 22.59 | Đang đánh giá G1 |
| acc12 | 23.14 |  |
| acc13 | 30.00 | GPU chưa xác minh |
| acc14 | 24.02 |  |
| acc15 | 29.16 |  |
| acc16 | 29.99 | I13 đã gửi chạy, tối đa 4 giờ |
| acc17 | 29.99 | Tài khoản mới; GPU đã xác minh |

**Tổng quota dương: 186.14 giờ**, chưa tính 30 giờ của acc13 vì GPU chưa xác minh. Quota âm được tính là 0.

**Hiện chưa cần thêm giờ GPU cho hàng đợi đã duyệt.** Lượt kiểm tra acc17 đã hoàn tất, tốn 0,00800 giờ. Token nằm ngoài Git, trong thư mục 0700 và file 0600.

Không còn giới hạn tổng số job; vẫn một job GPU mỗi tài khoản và một GPU mỗi process. Mỗi lần chạy cần kiểm tra lại quota, job đang hoạt động và quyền đọc nguồn private. Tổng quota không đồng nghĩa tất cả tài khoản đều rảnh.
