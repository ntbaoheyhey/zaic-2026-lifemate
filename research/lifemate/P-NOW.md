# P-NOW — v8.1, cập nhật 18:11 VN 04/11/2026
## Việc đang làm
Việc1 đã chốt và loại FLA+soft27,5; việc2 đang chờ R giao main FP16 đã kiểm hash/tensor và cấu hình needs.
Đã nhận INBOX 04/11 18:10: dùng v8.1, rút AGENTS còn15 dòng, giữ P-NOW≤30 dòng, đổi lịch mỗi giờ sang P-NOW.
## Job Kaggle của P
Không còn job P đang chạy. v8-p-fla-soft275-a152-01 / acc2 / notebook-zaic26-v8-p-fla-soft275-a152-01: push16:55:58, COMPLETE18:08:25, chốt18:09:18; không poll lại.
## Bước kế tiếp
Kiểm outputs/handoff/candidates.json và models.json; khi main ready, chuẩn bị smoke20 bằng scripts/prepare_merged_llm_audio.py, kiểm needs/hash/tensor trước claim. Lịch A hiện có ACTIVE theo v8.1 đã xác minh.
Đã push v8.1/kết quả việc1 tại7935520. CI:624unittest có data BTC và Ruff433file PASS; bản sửa Linux/PYTHONPATH37417c4 đã push; CI Linux còn1lỗi: test giả định outputs tồn tại ở checkout mới. Đã thêm tạo thư mục test,8test trong cwd trống PASS; full624test có data BTC và Ruff433file PASS; chuẩn bị push sửa test.
## Số liệu chốt
BEST C1+L3+E5+L5+ASR2 + LLM gốc: control22,730263/152,10timeout,11zero-call,P95 30,267403giây; gate timeout FAIL. Public22,59; PIPELINE-01/Docker/cộng tác GitHub đã xong.
FLA+soft27,5:20,737782/152,0timeout,13zero-call,P95 27,454426; delta−1,992481,CI95[−4,781172;+0,532581]. Claim done/journal1row, BEST không đổi.
Dev-B2/6,validation0/2; chỉ xét dev-B khi tăng≥3 cùng nền; chưa final_candidate.
## Đã loại
FLA+soft27,5: điểm giảm1,99 và CI95lower<−1; dù timeout−10/P95−2,81giây. Hạn mềm là lưới an toàn A30, không đánh đổi điểm; chưa đo A30.
Soft24: điểm giảm1,55; FLA conv riêng: giảm0,66,timeout+2; vLLM: khởi động quá90giây; LLM fast FT: đã loại.
## Chờ ai
R: main checkpoint-000200 đã train xong; chờ export/needs, hash/tensor và run.json đồng nhất download-manifest. Không chạm job R.
Shared state R18:12: main-merge-s1/main-common-s2 COMPLETE nhưng chưa ready; fastpair-h150 RUNNING. Chờ R chốt claims/metadata, không poll kernel R.
Người dùng: share notebook/dataset private cho group Zalo AI Challenge 2026; tự upload/nộp khi có bản phù hợp.
