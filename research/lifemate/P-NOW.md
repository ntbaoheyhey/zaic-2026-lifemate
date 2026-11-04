# P-NOW — v9 ACTIVE, 2026-11-04T19:23:25+07:00
## Việc đang làm
Đã nhận inbox v9; người dùng resume Phiên P; user_paused=false. V1: đã nhận merge train, xử lý3 conflict giữ luật v9 và cả2 test preflight; 649 unittest có data BTC PASS và Ruff PASS; thêm kernelspec cho2 fixture cũ. AGENTS14dòng/lịch A xong; merge952938a đã push. disk_guard dry-run518,92GiB/NORMAL,2Docker images;656unittest+Ruff PASS. V1 xong, chuẩn bị V2.
Đĩa đầu lượt 518GiB; theo disk-policy.md ngưỡng200/120/60; không cleanup ngoài phạm vi được phép.
## Job hiện tại
P không có job/claim chạy. R fastpair-h150 acc6 đang running, expected21:08VN04/11; không sửa/poll job R.
## Bước kế tiếp
V1: merge origin/codex/lifemate-train; full unittest với LIFEMATE_DATA_ROOT và Ruff; disk_guard stdlib dry-run mặc định có test; push đúng file P.
Đã bật lại lịch A hiện có lifemate-v6-ki-m-tra-v-ti-p-t-c-m-i-gi, mỗi giờ; prompt v9, giữ thread cũ; không tạo lịch.
V2: main checkpoint000200 với ASR2, 2 biến thể E5 fewshot2048/fewshot0 trong một notebook; smoke20 cả hai rồi audio152, không chờ R1.
Trước push: CPU2 đúng requirements,preflight4,quota/source-access,claim atomic,private,T4x2/FP16/pip giống control; tối đa3 acc P.
V3: cấu hình tốt hơn V2 tạo submission634; make_submission/validate PASS; BEST chỉ đổi theo luật giữ.
V4: control Mac BEST gold152 rồi audio152 timeout60 khi khóa chung rảnh; v9 cho phép MLX sàng lọc cùng nền, Kaggle quyết định BEST.
## Số liệu chốt
BEST C1+L3+E5+L5+ASR2 + LLM gốc: Kaggle22,730263/152,10timeout,11zero-call,P95 30,267403giây; timeout gate FAIL. Public22,59.
Main verified_export ở candidates.json: checkpoint000200,4.539.265.536tensor,tổngASR5.477.274.112,124lớp,metadata parity PASS.
Metadata main: outputs/kaggle/v8-r-main-merge-fp16-02/results/merged-llm-fp16; nguồn private acc8 version1,không tải weights nếu không cần.
FLA+soft27,5:20,737782,delta−1,992481,CI95[−4,781172;+0,532581],0timeout,13zero-call; đã journal/chốt claim,không chạy lại.
Dev-B2/6,validation0/2; chưa final_candidate; chỉ train full khi đúng lệnh người dùng.
## Đã loại / chờ
Soft24−1,55;FLA riêng−0,66;FLA+soft27,5−1,99;vLLM startup>90s;LLM fast FT. Không đánh đổi điểm cho hạn mềm; A30 chưa đo.
R1 còn running,không chặn V2 theo v9; không sửa state/worktree/job R. P-NOW cập nhật sau mỗi bước có kết quả.
