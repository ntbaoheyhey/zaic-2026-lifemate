# v8.2 — Phân luồng Mac / Kaggle và giới hạn đĩa (áp dụng cho cả P và R)

> Ghi ngày 04/11/2026 lúc 19:00 VN. Quy tắc này thay mục "Kaggle trước" trong mọi prompt cũ (v7-followup, v7.1, v8, v8.1).

## 1. Kiểm chứng nhận định của người dùng

Số liệu lấy từ các file journal `experiments*.jsonl`.

| | 03/11 (Mac chính) | 04/11 09:00–19:00 (chỉ Kaggle) |
|---|---|---|
| Lượt chạy model có ghi journal | khoảng 45 (20 MLX) | khoảng 46 |
| Lượt **chấm 152 mẫu ra quyết định** | khoảng 8–10 (A1, A4, L5, R1, E-…) | **5** (control, fast FT, flaconv, soft24, soft27,5) |
| Lượt lỗi khởi động / hạ tầng | ít | **≥ 7** (PEFT/TorchAO ×2, flaconv ×2, vLLM ×2, fastpair) |
| Lượt chỉ để smoke tài khoản hoặc onboarding | 0 | khoảng 10 |

**Kết luận: nhận định của người dùng là đúng.** Kaggle không chậm vì GPU. Một lượt 152 mẫu tốn khoảng 1 giờ GPU, tương đương Mac. Chậm là vì mỗi vòng lặp còn tốn:
- push, xếp hàng và nạp lại 9 GB model;
- lỗi môi trường (version pip/PEFT/FLA) chỉ lộ ra sau khi push;
- sleep 10 phút giữa các lần kiểm;
- tải về, kiểm provenance;
- giữ chỗ tài khoản.

Mỗi thay đổi nhỏ như prompt hay cờ agent mất 1,5–3 giờ mới có số. Trên Mac, cùng thay đổi đó cho số sau khoảng 1 giờ và không có lỗi môi trường.

**Phần cần chỉnh lại nhận định:**
- Số Mac (MLX 4-bit, chạy chậm hơn) và số Kaggle (T4 FP16) **khác nền**: control Mac 18,28, Kaggle 22,73. Vì vậy Mac chỉ dùng để **so cặp với control Mac**, không so chéo nền.
- **Latency** đo trên Mac vô nghĩa với grader. Mọi việc về tốc độ vẫn làm trên CUDA.

## 2. Phương pháp: sàng lọc nhanh trên Mac, xác nhận trên Kaggle

| Loại việc | Chạy ở đâu |
|---|---|
| Đổi prompt, few-shot, controller, cờ agent, hậu xử lý, validator argument, call đọc | **Mac** (MLX), so cặp với **control Mac cùng ngày** |
| Hậu xử lý thuần trên prediction có sẵn | **Mac CPU**, chạy lại trên prediction cũ, không cần model |
| Thử cách train ngắn (đổi recipe dữ liệu, LR, tỉ lệ empty), ≤ 1 giờ, LoRA nhỏ | **Mac** (MLX LoRA) trên tập con, chỉ để chọn hướng |
| ASR: thử context hoặc hotword, đo CER heldout | **Mac** nếu ≤ 1 giờ; nếu không thì Kaggle |
| Fine-tune đầy đủ (≥ 1 giờ), gộp, export FP16 | **Kaggle** |
| **Xác nhận** ứng viên đã thắng trên Mac (152 audio, so control Kaggle) | **Kaggle** |
| Latency, engine, kernel, hạn mềm | **Kaggle** (CUDA) |
| Submission public 634, Docker smoke | **Kaggle** |

### Quy tắc sàng lọc trên Mac
1. Chạy một **control Mac** cho BEST hiện tại trên 152 dev-A audio, chạy lại khi BEST đổi. Trên Mac, đặt timeout chẩn đoán 60 giây và ghi riêng số mẫu vượt 30 giây. Mac chỉ để đo chất lượng.
2. **Gold trước, audio sau:** với thay đổi prompt hoặc agent, chạy 152 gold trước (nhanh hơn, ít nhiễu). Delta ≥ +1 thì mới chạy audio.
3. **Gửi sang Kaggle** khi Mac thắng: delta > 0 và cận dưới CI95 > −0,5 (dễ hơn luật giữ), empty không xấu đi quá 2.
4. **Gom nhiều biến thể vào một notebook Kaggle:** nạp model một lần, rồi chạy control và tối đa 3 biến thể trên cùng 152 mẫu, tuần tự (ước tính ≤ 4,5 giờ, dưới giới hạn 12 giờ). Cách này bớt được chi phí push, xếp hàng và nạp model cho mỗi biến thể.
5. **Luật giữ BEST không đổi:** chỉ dựa trên số Kaggle, so cặp với control Kaggle (luật v7).
6. **Một job model trên Mac tại một thời điểm.** P và R dùng chung một khóa `outputs/handoff/mac-model.lockdir` (mkdir). Ghi id, phiên và giờ dự kiến xong vào `outputs/handoff/mac-model.json`. Không giữ quá 2 giờ mỗi lần. Đang chờ khóa thì làm việc khác.
7. **Trước khi push Kaggle** luôn chạy preflight 4 bố cục, và **dry-run 2 mẫu bằng CPU trên Mac** với đúng `requirements` của runtime Kaggle (venv riêng) để bắt lỗi version trước.

## 3. Giới hạn đĩa (bắt buộc với job chạy lâu hoặc chạy qua đêm)

- **Sàn trống:** trước mỗi job trên Mac, mỗi lần tải output, và mỗi lần build Docker, kiểm `df -h` ổ chứa repo. **Dưới 120 GB trống thì không bắt đầu job mới**: dọn theo mục dưới trước. Dưới 60 GB thì dừng mọi job trên Mac, ghi HANDOFF, nhắn người dùng.
- **Không giữ bản thừa trên Mac:**
  - output Kaggle chỉ tải về file nhẹ (prediction, summary, log ≤ 50 MB);
  - checkpoint và trọng số giữ trên Kaggle (dataset hoặc kernel output private);
  - Mac chỉ giữ bản MLX đang dùng để sàng lọc.
- **Lưu trữ lâu dài:** checkpoint hoặc release cần giữ mà không cần dùng ngay thì đẩy lên **Google Drive**, nếu Mac có thư mục Google Drive for desktop. Tìm trong `~/Library/CloudStorage/GoogleDrive-*`. Đặt vào thư mục `LifeMate-archive/<tên>/` kèm SHA256. Chỉ xoá bản local sau khi kiểm lại hash trên Drive, và ghi vị trí mới vào `docs/handover/RESOURCES.md`. Không có thư mục Drive thì giữ trên Kaggle dataset private và nhắn người dùng một dòng. **Không xoá bản duy nhất** của model trong BEST.
- **Sau mỗi lượt Mac:** xoá cache trung gian của chính run đó (audio đã giải mã, log debug), giữ prediction và summary.
- **Docker:** sau khi đã có `.tar` và SHA256 thì `docker image prune` các image trung gian. Không giữ nhiều hơn 2 image LifeMate.
