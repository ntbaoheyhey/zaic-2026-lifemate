# Gói triển khai offline — trạng thái 03/11/2026

Best hiện tại là C1+L3+E5+L5, min-generation-seconds=3. Package local v4 E5
`outputs/deployment-c1l3e5-v4-01` và image `lifemate-c1l3e5:v4-01`
đã build cho `linux/amd64`; entrypoint, dependency và metadata checkpoint đã kiểm
trong container với network tắt. Đây là snapshot v4: chưa chạy image này trên CUDA.
Các notebook v5.1 đã chạy smoke CUDA, nhưng chưa có quality đầy đủ hoặc bundle cuối.
Image C1+L3 cũ chỉ còn là bản đối chứng.

1. Đọc `package.json` để xác định cấu hình, revision, bank và file hashes. Không
   gán số của C1+L3 cho E5. Bank portable có 530 ví dụ nguyên byte từ train gốc;
   file membership chỉ có partition train, không chứa dev-B/validation.
2. Khi best hoặc code thay đổi, tạo output mới bằng
   `scripts/prepare_submission_package.py`; không sửa package cũ. Builder kiểm
   model allowlist, tensor thật và membership trước khi copy. Snapshot này không có adapter.
3. Build local bằng
   `docker buildx build --platform linux/amd64 --load --tag lifemate-candidate:NEXT outputs/deployment-NEXT`.
   Không push image hoặc đổi quyền chia sẻ. Base Python đã pin digest; dependency
   chính là Torch 2.6.0 CUDA 12.4, Transformers 5.13.0, Accelerate 1.12.0 và NumPy 2.4.6.
   Đây là dependency của image v4 cũ. Notebook hiện đo Torch 2.11.0 CUDA 13.0;
   chưa được coi hai môi trường tương đương. Bundle K8 phải khóa dependency theo
   backend CUDA đã chọn, rồi đo lại đủ 152 audio bằng cùng entrypoint.
4. Kiểm mở chương trình, không inference:
   `docker run --rm --platform linux/amd64 --network none lifemate-c1l3e5:v4-01 --help`.
   Đây không phải benchmark GPU hoặc kiểm chất lượng model.
5. Kiểm metadata bằng script, không load trọng số hay gọi forward:
   `docker run --rm --platform linux/amd64 --network none -i --entrypoint python lifemate-c1l3e5:v4-01 - --package lifemate < scripts/audit_deployment_metadata.py`.
   LLM có 723 tensor khớp trực tiếp; loader khai báo bỏ 15 tensor MTP và buộc lm_head
   vào embedding đã có. ASR có 612 tensor khớp. Không bỏ qua key/shape lạ.
6. Khi có GPU, mount input theo contract BTC và đặt `LIFEMATE_DATA_ROOT`; entrypoint
   nhận cả thư mục phẳng và thư mục có split. Output là `result/submission.jsonl`.
   Input được giữ nguyên; alias thư mục không copy environment. Chỉ ToolEnv đọc
   environment và mỗi mẫu tạo đúng một ToolEnv, giữ toàn bộ actual calls.
7. Dùng `--dev-a-bundle` cho kiểm dev-A đã audit. Public/private không được tự retry
   hoặc resume. Giữ prediction, run, summary và watchdog; hash chưa biết sau timeout
   không được bịa. Schema failure rows vẫn phải đối chiếu scorer BTC.
8. Sau số CUDA, quality gates và validation mới chốt Docker/checksum để người dùng
   nộp. Không có tác vụ upload/nộp portal trong các bước đã làm.

Audit meta đếm 4.539.265.536 tham số LLM và 782.426.112 ASR; tổng
5.321.691.648. Tổng conservative từ headers là 5.597.873.664, vẫn dưới 6B.
Các số này không chứng minh độ trễ: image hiện thiếu fast-path FLA/causal-conv1d
và dùng Torch fallback. Cần đo thật P95 ≤25 giây, timeout ≤2%, watchdog 30 giây.

EntryPoint trên HEAD còn chặn chạy bằng source khác package để bảo vệ provenance
và resume. Khi dùng script ngoài container, phải dùng đúng bản source/installation
khớp package; các image đã build dùng source riêng đã đóng băng bên trong.

Xem [checklist](submission-checklist.md), [báo cáo hiện hành](../research/lifemate/autopilot-report.md)
và [phân công Kaggle](../kaggle/ACCOUNTS.md). Số CUDA mới ở
[cuda-report](../research/lifemate/cuda-report.md). Các job C1+L3 trước đây là đối chứng;
job train/CUDA cho E5 cần được cập nhật trước khi xem là bản khuyến nghị.
