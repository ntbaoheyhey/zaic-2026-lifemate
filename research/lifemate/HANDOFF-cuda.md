# HANDOFF Phiên 1 (CUDA) — 03/11/2026, commit nền 35525c1
## Đang làm (task, job Kaggle đang chạy: tài khoản, slug, bắt đầu lúc, dự kiến xong)
K3 bản 01 acc2/acc3 lỗi trước model load vì dataset mount lồng nhau; results và journal đã giữ.
K3 bản 02 acc2/acc3 đã push private v1 lúc 16:51/16:52 VN; cùng dữ liệu và LR, GPU yêu cầu T4x2.
K1 audio B0/B1 bản 02 acc1 đã push private v1 lúc 16:52 VN; chưa có số CUDA.
Safari đã dừng điều khiển theo yêu cầu người dùng. Tiếp tục qua CLI và CPU local.
## Best đang đóng gói (theo BEST.json, commit)
C1+L3+E5; remote BEST vẫn c90644b, native, block-repeated-calls, bank E5, budget 2048.
Không adapter; ASR context/postprocess none. Không chạy model trên Mac.
## Số CUDA (backend, GPU, dtype; dev-A gold/audio; P50/P95; timeout)
Chưa đo CUDA. Mac gold 31,811821; audio 14,442356; P95 30,0176 giây, timeout 8/152.
## Task đã xong (mỗi task một dòng, kèm số chính)
K0: CLI 2.2.5, 5/5 tài khoản dùng được, token mode 600; draft PR #8 vào main.
K3 chuẩn bị: 2450 train + 91 heldout từ train gốc, LR 1e-4/5e-5, hash Hub đúng pin.
K1 CPU: NaN/overflow guard LLM/ASR, dừng sau prefix5 lỗi; 2 kiểm tensor CPU xanh.
K3 mount: test thực thi setup cell với mount lồng nhau và từ chối input mơ hồ; 354 unittest xanh.
Tên mới theo [Notebook]ZAIC26_ và [Dataset]ZAIC26_, đều dưới 50 ký tự.
Nhóm Zalo AI Challenge 2026 private đã kiểm trên web; ba dataset K1/K3 đã chia sẻ.
K5 CPU: trainer Qwen chính thức đã ghim; cần LoRA và mapping runtime. T009 phủ 1080 nguồn, 3516 audio riêng.
## Task kế tiếp
Ba kernel đã gửi bằng CLI; đọc trạng thái sau 17:02 VN, không suy GPU/dtype từ yêu cầu.
Theo dõi mỗi job cách ít nhất 10 phút; trong lúc chờ tích hợp trainer K5, tách heldout theo nguồn.
Nguồn K5 và giới hạn phiên bản trong cuda-report.md; PR #8 đã cập nhật mô tả.
K2 audio đủ 152 ID sau khi chọn backend; gold giữ local theo mục 1.2.
## Tài khoản Kaggle (acc1–acc5: dùng được không, giờ GPU đã dùng, job)
Quota thiết lập: acc1 2,46/30 giờ; acc2–acc5 0/30 giờ. Chưa cập nhật quota sau các run lỗi.
K3 bản 01 đã kết thúc. K1 acc1, K3 acc2/acc3 bản 02 đã submitted; chờ trạng thái thực.
## Validation (y/2)
0/2; chỉ mở sau khi có ứng viên đủ số CUDA dev-A audio.
## Đã bỏ qua vì bị cấm
Không upload gold dev/validation, nhãn/final_state hoặc weights Mac; không inference/train trên Mac.
Không helper, chi tiền, public, portal, Drive, merge main hoặc force-push.
Ngoại lệ: lịch ti-p-t-c-c-ng-vi-c-lifemate gửi đúng “tiếp tục công việc” mỗi 15 phút; tôn trọng stop/pause.
Người dùng xác nhận chat này là Phiên 1; chỉ thị Phiên 2 tự đính kèm không đổi vai trò.
## Việc người dùng làm
Notebook vào nhóm còn chờ thao tác sharing của owner; CLI public không có trường quyền nhóm.
Không tự bật lại điều khiển Safari. Dataset đã ở nhóm; notebook luôn private.
