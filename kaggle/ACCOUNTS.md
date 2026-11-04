# Kaggle — kiểm tài khoản v7.2 ngày 04/11/2026

Dùng chung acc1–acc8 qua claims và mkdir lock; v8 cho R tối đa4 tài khoản.
Bảng quota là snapshot 10:04–10:20 VN, phải kiểm lại trước mỗi claim.
CLI OK gồm kernels list --mine và datasets list --mine; không chứa danh tính.

| Tài khoản | Token OK | CLI OK | GPU OK | Giờ còn | Ghi chú |
|---|---|---|---|---:|---|
| acc1 | OK | OK | Đã có run T4×2 | 22.28 | A control đang chạy |
| acc2 | OK | OK | Đã có run T4×2 | 22.85 | Rảnh ở lần kiểm inventory |
| acc3 | OK | OK | Đã có run T4×2 | 25.3 | A trial đang chạy |
| acc4 | OK | OK | Đã có run T4×2 | 19.73 | B train chính đang chạy |
| acc5 | OK | OK | Đã có run T4×2 | 27.55 | Common smoke đã xong |
| acc6 | OK | OK | PASS T4×2 + CUDA + Internet | 29.99 | Kiểm lại04/11 15:28 PASS, đã gỡ unavailable |
| acc7 | OK | OK | PASS T4×2 + Internet | 30.00 | CPU và GPU smoke private đều PASS |

| acc8 | OK | OK | PASS T4×2 + Internet | 30.00 | GPU smoke COMPLETE/PASS04/11 15:09, quota thực15:06 |

acc6, acc7 và acc8 đã xác minh GPU T4×2 và Internet bằng smoke private. acc6 kiểm lại v8-r-acc6-gpu-recheck-01 PASS lúc04/11 15:28: CUDA thấy2 GPU, smoke6,71s, quota29,99h. Đã gỡ unavailable; nguyên nhân lỗi runtime trước chưa xác định.
Notebook/dataset mới cần Share group Zalo AI Challenge 2026 quyền xem.

## Lịch sử trước v7.2

# Kaggle — Phiên 1 v5.1, kiểm ngày 03/11/2026

CLI 2.2.5 chạy từ venv Kaggle riêng bằng Python 3.12. Cả năm tài khoản đã qua
`kernels list --mine --page-size 1`; token đều có mode 600. Mỗi lệnh chỉ đặt
`KAGGLE_API_TOKEN` từ đúng thư mục trong `kaggle/accounts.local.json`; không dùng
credential mặc định, không ghi token hoặc danh tính vào git. Cấu hình local được ignore.

| Tài khoản | GPU đã dùng/cấp | Việc |
|---|---:|---|
| acc1 | 4,76/30 giờ | K1 smoke → backend → K2 audio; gold sau audio nếu còn giờ |
| acc2 | 0,29/30 giờ | K3 LoRA E5 LR 1e-4 |
| acc3 | 0,20/30 giờ | Đối chứng ASR heldout khi trống; LLM LR 5e-5 vẫn chờ acc2 qua 50 update |
| acc4 | 0/30 giờ | K2 audio rồi K4 adapter |
| acc5 | 0,18/30 giờ | K5 ASR rồi K6/K8 |

Đây là số `kaggle quota --csv` thực tế; acc1 cập nhật sau smoke02, acc2/acc3/acc5 trước các job mới, reset 07/11/2026 07:00 VN.
acc6 và acc7 đã được thêm theo v7.2; xem bảng hiện hành phía trên. `outputs/cuda-state.json` lưu quota, job và thời điểm cập nhật.

[Tài liệu Kaggle](https://www.kaggle.com/docs/notebooks) nêu phiên CPU/GPU tối đa
12 giờ; [quota](https://www.kaggle.com/docs/efficient-gpu-usage) thay đổi theo tuần.
[Thông báo concurrency](https://www.kaggle.com/general/105509) nêu một interactive
và hai commit sessions, nhưng thông báo cũ chưa xác nhận hạn mức riêng hiện tại.
Phiên này chỉ khởi chạy một job GPU mỗi tài khoản; không thay đổi notebook chung.

CLI `kernels push --accelerator NvidiaTeslaT4` chọn T4x2; P100 đã bị đánh dấu
retired và có thể được thay GPU khác, nên không coi yêu cầu P100 là số GPU thực.
`datasets create` mặc định private, tuyệt đối không thêm `--public`.
`datasets version` giữ phiên bản cũ, không dùng `--delete-old-versions`.
Metadata owner chỉ được điền trong output local bị ignore. Theo dõi job bằng
`kernels status` cách ít nhất 10 phút, tải bằng `kernels output -p` vào results.

Các job `t9-latency-*`, `audio-c1l3-v4-01`, `t6k-lora-c1l3-*` là cấu hình cũ,
không dùng làm best E5. `t6k-lora-e5-*` khớp renderer E5 nhưng cần kiểm lại setup,
hash, GPU và resume trước chạy. `deploy-c1l3e5-v4-01` có weights Mac nên không
upload theo v5; phải tạo gói mới tải HF đúng pin trên Kaggle.

K3 v5 đã push private version 1: acc2 lúc 16:32:48 và acc3 lúc 16:32:54 VN.
Kernel dùng tiền tố `lifemate-run-`; dataset dùng `lifemate-`. Kaggle từ chối
HTTP 409 nếu title kernel trùng title dataset, kể cả khi chưa có kernel.
Hai lượt từ chối acc2 xảy ra trước khởi chạy, không phải model runs.

V5.1 cho phép transcript gold dev-A trong dataset private để đối chiếu CUDA gold,
sau K2 audio nếu còn giờ. Không upload nhãn, final_state hoặc gold dev-B/validation.
Nếu private dataset không đọc được từ tài khoản khác, ghi yêu cầu cấp quyền xem
và tạo bản riêng nếu dung lượng cho phép; không đổi public hoặc quyền chia sẻ.

Ngày 03/11, hai run K3 bản 01 lỗi trước model load do mount dataset lồng nhau.
Bản 02 tìm manifest dưới input root, yêu cầu đúng một bundle và giữ nguyên dữ liệu,
LR, GPU yêu cầu cùng versions. Hai lỗi có journal riêng, không có số quality.
Tên mới dùng `[Notebook]ZAIC26_` và `[Dataset]ZAIC26_`, dưới 50 ký tự.
Nhóm private `Zalo AI Challenge 2026` đã được xác minh trên web; ba dataset
K1/K3 đã chia sẻ vào nhóm. Notebook chưa xác minh quyền nhóm vì API public không
có trường sharing. Người dùng đã dừng điều khiển Safari; không thao tác UI thêm.

V5.1: mọi push mới cần CPU preflight bốn bố cục và GPU smoke riêng ≤15 phút.
Không chạy lại notebook bản 03: cả ba ERROR; K1 lỗi kiểu trả về tokenizer, K3 OOM.
Mỗi tài khoản tối đa một job GPU; quota còn dưới 3 giờ thì không gửi train dài.

Đã kiểm lại help CLI 2.2.5 cho kernels push, datasets create/version: không có
cờ group/share. Metadata public không có trường group. Người dùng đã yêu cầu
bỏ qua điều tra sharing. Chỉ ghi pending trong group_sharing; không thao tác trình duyệt.

Điều phối 20:36 VN: dùng acc3 đang trống cho ASR gốc/heldout trong lúc acc5 train ASR.
Không mở nhánh LR LLM thứ hai; acc4 vẫn dành cho K2 audio ưu tiên.
