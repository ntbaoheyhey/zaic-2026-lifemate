# LifeMate v7.2 — Follow-up cho cả 3 phiên: dùng chung acc1–acc7 bằng cơ chế giữ chỗ

> Dán **nguyên đoạn này vào cả 3 chat** (A, B, C). Đoạn này ghi đè mọi phân chia tài khoản trước đó (bảng acc trong v7, follow-up Kaggle, `accounts.json` của v7.1). Các luật khác giữ nguyên. Lưu vào `research/lifemate/codex-v7.2-accounts.md` trong nhánh của bạn.

---

## 1. Thay đổi

- **Phiên nào cũng được dùng mọi tài khoản acc1–acc7** (người dùng vừa thêm acc6, acc7). Không còn tài khoản riêng của phiên nào, và không còn cơ chế nhường bằng `accounts.json`. File đó giữ lại làm lịch sử, không đọc nữa.
- Luật Kaggle vẫn giữ: mỗi tài khoản **chỉ một job GPU tại một thời điểm**; không gửi job dài cho tài khoản còn dưới 3 giờ GPU; mọi thứ để private và nhắc người dùng thêm group "Zalo AI Challenge 2026".
- Mọi lần push lên Kaggle đều phải **giữ chỗ trước** trong file chung `outputs/handoff/kaggle-claims.json` (ở thư mục `outputs/` chung, mọi worktree đều thấy qua symlink).

## 1b. Kiểm acc6 và acc7 trước khi dùng (phiên nào đọc trước thì làm, một lần)

1. `kaggle/accounts.local.json` đã có acc6 và acc7, nhưng hai dòng này đang ghi đường dẫn tuyệt đối. Sửa thành dạng `~/.kaggle-acc6` và `~/.kaggle-acc7` cho giống acc1–acc5. File này không commit.
2. Với từng tài khoản acc1–acc7: kiểm file `access_token` có trong thư mục, rồi dùng `~/.kaggle-venv/bin/kaggle` với `KAGGLE_API_TOKEN` từ file đó để chạy `kernels list --mine` và `datasets list --mine`. Không in token ra.
3. Riêng acc6, acc7 là tài khoản mới, nên kiểm thêm:
   - tài khoản đã xác minh số điện thoại, nếu không thì Kaggle không cho bật GPU và Internet;
   - push được một notebook smoke CPU rất ngắn (in phiên bản Python, private), rồi một smoke GPU ≤ 5 phút in `nvidia-smi`, xác nhận có T4×2;
   - ghi số giờ GPU còn lại.
4. Ghi bảng 7 dòng vào HANDOFF và vào `kaggle/ACCOUNTS.md` (chỉ nhãn accN, không tên tài khoản, email hay token). Cột: token OK, CLI OK, GPU OK, giờ còn, ghi chú. Sửa dòng "Không có acc6" trong `ACCOUNTS.md`.
5. Tài khoản nào lỗi (thiếu token, 401, chưa xác minh điện thoại) thì đánh dấu `unavailable` trong `kaggle-claims.json` với `note`, rồi nhắn người dùng một dòng nói cần làm gì. Không ai được claim tài khoản `unavailable` cho tới khi kiểm lại đạt.
6. Notebook smoke của acc6, acc7 cũng để private. Nhắc người dùng thêm group "Zalo AI Challenge 2026" nếu cần.

## 2. File giữ chỗ

```json
{"schema_version": 1, "claims": [
  {"account": "acc1", "session": "A", "job": "v7-a-...", "kernel_slug": "...",
   "status": "claimed | running | done | failed | released | unavailable",
   "claimed_at": "<thời gian VN>", "expected_end": "<thời gian VN>",
   "gpu_hours_estimate": 1.0, "note": "..."}]}
```

Một tài khoản được coi là **bận** khi có claim ở trạng thái `claimed` hoặc `running`.

## 3. Quy trình bắt buộc trước mỗi lần push

1. **Khóa:** tạo thư mục `outputs/handoff/kaggle-claims.lockdir` bằng `mkdir`. Lệnh này nguyên tử trên macOS: nếu thư mục đã tồn tại thì phiên khác đang giữ khóa, chờ 5 giây rồi thử lại, tối đa 2 phút. Khóa nào cũ hơn 10 phút được coi là kẹt: xóa và ghi một dòng vào HANDOFF.
2. Đọc `kaggle-claims.json`. Chọn tài khoản theo thứ tự:
   - không có claim bận;
   - `kernels list --mine` của tài khoản đó không có kernel nào đang `running` hay `queued` (đề phòng job cũ chưa ghi claim);
   - còn đủ giờ GPU cho job, cộng thêm 3 giờ dự phòng;
   - trong các tài khoản đủ điều kiện, chọn tài khoản **còn nhiều giờ GPU nhất**.

   Riêng job train cần resume từ checkpoint thì chọn tài khoản có cùng loại GPU, dtype và version với run trước. Các tài khoản đều dùng T4×2, nên thường tài khoản nào cũng được.
3. Ghi claim mới với `status: "claimed"` (ghi atomic: ghi ra file tạm rồi `mv`), rồi **xóa khóa** (`rmdir`).
4. Push. Thành công thì cập nhật claim sang `running` và điền `kernel_slug`. Push lỗi thì sang `failed` hoặc `released`. Mỗi lần cập nhật claim cũng phải lấy khóa như bước 1.
5. Job xong hoặc lỗi: cập nhật `done` hoặc `failed`, ghi giờ GPU thực tế. Từ lúc đó tài khoản rảnh.

**Không bao giờ push lên tài khoản đang có claim bận của phiên khác**, kể cả khi bạn nghĩ job của họ đã xong. Muốn giải phóng claim của phiên khác thì chỉ làm khi: `kernels status` của đúng `kernel_slug` đó đã là COMPLETE, ERROR hoặc CANCELLED, **và** claim đã quá `expected_end` 30 phút. Khi đó đổi sang `released` kèm `note` ghi lý do, rồi ghi một dòng vào HANDOFF của bạn.

## 4. Chia tài khoản công bằng khi thiếu

- Mỗi phiên giữ **tối đa 3 tài khoản cùng lúc**. Phiên được dùng tài khoản thứ 4 trở lên khi các tài khoản còn lại đã rảnh hơn 30 phút mà hai phiên kia không có job nào đang chờ (kiểm HANDOFF hoặc state của họ).
- Khi thiếu tài khoản, ưu tiên theo thứ tự: (1) **A đánh giá model mới**, kể cả mốc control; (2) **B resume job train đang dở**; (3) **C** chạy cổng CUDA, submission public, kiểm Docker; (4) **B train biến thể mới**.
- Đang chờ tài khoản thì làm việc CPU khác, rồi kiểm lại sau mỗi 10 phút. Không kết thúc lượt.

## 5. Dọn trạng thái ngay bây giờ (phiên nào đọc đoạn này trước thì làm)

Lấy khóa, rồi tạo `kaggle-claims.json` nếu chưa có. Với mỗi job đang chạy mà phiên bạn biết, thêm claim `running`. Phiên nào cũng phải làm việc này cho job của chính mình:
- **A:** `v7-a-pub-asr2-trial-01` trên acc3, cùng mọi job A đã push trên acc1.
- **B:** `v6-ft-main-epoch-01` trên acc4 (hoặc job resume của nó), cùng mọi job B đã push.
- **C:** mọi job C đã push mà chưa xong.

Sau đó kiểm `kernels list --mine` trên cả 7 tài khoản. Kernel nào đang chạy mà chưa có claim thì ghi claim với `session: "unknown"` và `note`, để không ai đè lên. Ghi kết quả ≤ 10 dòng vào HANDOFF của bạn.

## 6. Ghi chú

- Quota mỗi tài khoản 30 giờ GPU mỗi tuần, reset 07/11 lúc 07:00 VN. Ước tính giờ trước khi claim.
- Không cần hỏi người dùng khi chọn tài khoản. Nếu cả 7 tài khoản đều bận hoặc hết giờ, ghi vào HANDOFF và chờ.

## Bổ sung acc8 theo lệnh người dùng 04/11/2026

Người dùng đã cấp token và yêu cầu thêm tài khoản thứ 8. Pool mở rộng thành acc1–acc8; giới hạn 3 tài khoản/phiên, thứ tự ưu tiên, khóa mkdir, dự phòng 3 giờ và mọi quy tắc còn lại giữ nguyên. acc8 dùng `~/.kaggle-acc8` trong cấu hình local, không commit token. Kiểm CLI/dataset, quota, smoke CPU private rồi GPU tối đa 5 phút/T4×2 trước khi cho job model dùng tài khoản.
