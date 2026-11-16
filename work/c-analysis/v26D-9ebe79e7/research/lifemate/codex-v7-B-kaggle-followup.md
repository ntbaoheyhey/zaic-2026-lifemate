# LifeMate v7 — Follow-up: việc gì chạy được trên Kaggle thì đẩy hết lên Kaggle

> Dán **nguyên đoạn này vào cả 3 chat** (A, B, C). Mỗi phiên đọc mục chung và mục của mình. Đoạn này ghi đè prompt v7 ở những chỗ nói khác; mọi luật khác của v7 giữ nguyên.

---

## 1. Mục chung (cả 3 phiên)

**Yêu cầu mới của người dùng: mọi việc chạy model đều làm trên Kaggle, không chạy trên Mac.**

Mac **chỉ** còn dùng cho: git, viết code, test + Ruff, preflight notebook, đóng gói dataset/notebook, gọi Kaggle CLI, chấm điểm từ prediction đã tải về (CPU nhẹ), build Docker và `docker run` CPU 2 mẫu để kiểm cấu trúc.

**Không chạy trên Mac nữa:** inference MLX (gold, audio, public), đo ASR trên CPU (làn CPU của v6/v7 bỏ), gộp adapter hay chuyển đổi model. Các việc đó chuyển lên Kaggle: gộp adapter làm ngay trong notebook Kaggle, model đã gộp truyền giữa các job bằng output của kernel trước (`kernel_sources`) hoặc dataset private, không tải 9 GB về Mac rồi upload lại.

**Ngoại lệ duy nhất cho Mac:** khi đường Kaggle bị chặn thật (cả các tài khoản của phiên đều hết giờ GPU, hoặc Kaggle lỗi hệ thống liên tục quá 2 giờ). Khi đó ghi lý do vào HANDOFF trước, rồi mới được chạy trên Mac, và chỉ phiên A được chạy.

**Số đo phải cùng nền.** Số Mac MLX 4-bit và số Kaggle T4 FP16 không so trực tiếp với nhau. Từ giờ mọi so sánh giữ/bỏ dùng số Kaggle, **cùng loại GPU (T4×2), cùng dtype, cùng version pip**. Ghi `"platform":"kaggle","gpu":"...","dtype":"..."` cho mọi run. Số Mac cũ giữ làm lịch sử.

**Chia tài khoản mới:**

| Tài khoản | Phiên | Việc |
|---|---|---|
| acc1 | A | Mọi lượt đánh giá dev-A (gold, audio, ASR) |
| acc2, acc4, acc5 | B | Train LLM, ASR; gộp adapter trên Kaggle |
| acc3 | C | Smoke CUDA, submission public, kiểm Docker |

Phiên nào hết việc trên tài khoản của mình mà phiên khác đang có hàng đợi dài, được **nhường** tài khoản bằng cách ghi vào `outputs/handoff/accounts.json` (`{"acc3": {"lent_to": "A", "until": "..."}}`); phiên nhận chỉ dùng khi thấy dòng đó. Không tự lấy tài khoản của phiên khác.

Quota: mỗi tài khoản 30 giờ GPU mỗi tuần, reset 07/11 07:00 VN. Một job GPU mỗi tài khoản. Không gửi job dài cho tài khoản còn dưới 3 giờ. Mọi notebook và dataset private, nhắc người dùng thêm group "Zalo AI Challenge 2026".

---

## 2. Phiên A (đánh giá, dùng acc1)

1. **Không chạy job model nào trên Mac nữa.** Nếu đang có job MLX chạy dở (ví dụ A1 agent audio 152 với ASR fine-tune), cho nó chạy xong và ghi kết quả như lịch sử, nhưng **không** dùng nó để đổi BEST.
2. **Mốc mới trên Kaggle (làm đầu tiên):** chạy BEST hiện tại (C1+L3+E5+L5, ASR gốc, LLM gốc) trên 152 dev-A **audio** bằng đường CUDA đã sửa EOS, acc1. Đây là control cho mọi so sánh sau. Nếu phiên C chưa xác nhận smoke 20 mẫu (`outputs/handoff/cuda.json`), chạy smoke 20 trước trên acc1, rồi chạy đủ 152.
3. Sau đó, mỗi lần một yếu tố, đều trên acc1, 152 dev-A audio, so cặp với control Kaggle theo luật chọn v7 mục 2:
   - A1: chỉ đổi ASR sang ASR fine-tune (bản FP16 gộp `models/p2-asr-ft-396-fp16-v5-02`, upload dataset private một lần kèm hash).
   - A3: LLM fine-tune từ phiên B (gold trước nếu cần lọc, rồi audio), rồi tổ hợp ASR + LLM fine-tune.
   - A4, A5: các thay đổi prompt/controller như v7.
4. Đọc model từ `outputs/handoff/models.json` của B: dùng trường `"kaggle_source"` (kernel output hoặc dataset) thay cho đường dẫn MLX.
5. **Submission public:** không tạo trên Mac nữa. Khi BEST đổi, ghi yêu cầu vào `outputs/handoff/public-requests.json` (`{"config": ..., "best_commit": ..., "status": "requested"}`); phiên C tạo trên Kaggle.
6. Dev-B và validation (vẫn chỉ phiên A dùng) cũng chạy trên Kaggle acc1, ghi journal trước như cũ. Dataset dev-B/validation chỉ chứa input + audio + environment, không nhãn, private, chấm local.
7. Khi acc1 hết giờ: xin nhường tài khoản theo mục 1, hoặc chờ reset; ghi rõ trong HANDOFF.

## 3. Phiên B (train, dùng acc2, acc4, acc5)

1. **Gộp adapter trên Kaggle, không trên Mac.** Thêm bước gộp vào cuối notebook train (hoặc một notebook gộp riêng, GPU hoặc CPU của Kaggle), xuất bản FP16 đã gộp, kiểm gộp đúng từng lớp, đếm tensor. Không cần bản MLX nữa.
2. Ghi vào `outputs/handoff/models.json` thêm `"kaggle_source"`: slug kernel output hoặc dataset private chứa model đã gộp, kèm hash. Phiên A dùng trường này.
3. **ASR vòng 2:** train và đo CER trên Kaggle (heldout 350 audio train và 152 dev-A, chỉ ASR, không agent). Không đo CER trên Mac nữa.
4. Các việc còn lại của B giữ nguyên v7.

## 4. Phiên C (deploy, dùng acc3)

1. Smoke 20 mẫu EOS: nếu chưa push thì push trên **acc3**. Kết quả ghi `outputs/handoff/cuda.json`. Phiên A dùng kết quả này để biết đường CUDA đã dùng được.
2. **Cổng CUDA 152 mẫu:** dùng luôn run control và các run của phiên A trên acc1 (cùng cấu hình, cùng GPU), không chạy trùng. Cổng tính trên những run đó theo v7 mục 2 của prompt C.
3. **Submission public:** xử lý mọi yêu cầu trong `outputs/handoff/public-requests.json` trên Kaggle. Cấu hình qua cổng thì chạy acc3, chia 634 mẫu thành nhiều phần nếu một phiên 12 giờ không đủ (mượn tài khoản theo mục 1 nếu được nhường). Không tạo trên Mac. Ghi trạng thái lại vào file yêu cầu, bảng vào `research/lifemate/public-submissions-kaggle.md`.
4. Docker: build và `docker run` CPU 2 mẫu trên Mac vẫn được (chỉ kiểm cấu trúc). Kiểm chất lượng và tốc độ của image trên Kaggle acc3 bằng cùng entrypoint và cùng version pip.
