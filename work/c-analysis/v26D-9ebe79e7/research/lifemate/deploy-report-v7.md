# Báo cáo Phiên C v7.3 — 2026-11-04T14:37:55+07:00

PIPELINE-01 đã build linux/amd64 từ runtime v7-c-py313-02. Gói57file khớp toàn bộ hash source/checkpoint A yêu cầu; không đổi BEST. CPU structural2 PASS:2input/2audio, không nạp model.

Docker save đã xong: outputs/release/pipeline-01/pipeline-01-chua-qua-cong-timeout.tar (13506831360byte).
SHA256: 9c7c7599efeff054036f5af16fefefb40e67583bc3587405005a9276e34cfa19.
README tiếng Việt9bước và SHA256SUMS có trong cùng thư mục. Request đã done; tar được hash lại khớp. Smoke5 v73-c-pipeline01-s5-01 acc3 COMPLETE,5/5 mẫu đúng format,0 timeout,0 lỗi,0 state hash không biết. Claim acc3 đã done.

Entry point và package hash khớp Docker; Python3.13.16 và57version pip khớp runtime. Kaggle T4 FP16: P50=23,266giây,P95=27,722giây. Bằng chứng: outputs/release/pipeline-01/verification.json và kaggle-smoke5.json; manifest release.json giữ nguyên trạng thái lúc build để khớp bên trong image.

Gate FAIL: control152 có10timeout, vượt3. README/tên image ghi “chưa qua cổng timeout”. Frozen source dùng FP16 trên T4, tự chọn BF16 trên A30; không chứng minh chất lượng/latency A30.

Nhánh latency flaconv-s20-02 lỗi cache lúc startup,0prediction, đã ghi đúng1journal. Sửa cache view và kiểm581unittest/Ruff PASS; flaconv-s20-03 acc1 vẫn RUNNING lúc14:36:13, kiểm từ14:46:13; lỗi lần3 thì dừng nhánh.

Mọi model run trên Kaggle. Người dùng tự upload Drive; không nộp portal, không dọn disk, không thay state/lịch A/B.
