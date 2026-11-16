# W — rà soát E1 sau khi duyệt v12

Thời điểm: 2026-11-05T23:01:45+07:00. Q triển khai duy nhất v12-q-e1-repeat-a152-01; W bỏ job dự kiến trùng và chỉ đọc file/phân tích CPU nhẹ. Đây là ảnh chụp lúc review, không phải trạng thái hoàn tất E1.

## Kết luận trước khi push

**Cần Q hoàn tất preflight trên notebook cuối và chặn tổng ngân sách job.** W không sửa runner/notebook của Q, không claim/push và không tải/nạp model. Chi tiết máy đọc: outputs/v12-w-e1/readiness-review-01.json; bàn giao: outputs/handoff/research-v12.json. [W12-039–041]

| Hạng mục | Bằng chứng và việc cần làm |
|---|---|
| Cấu hình BEST MMR | Sáu nhóm manifest của E1 bằng run v11-p-retrieval-a152-01: input, bundle, package, source, runtime, external weights. Hash BEST trong plan khớp repo chính; runner khớp hash và chọn main-mmr-quota. [W12-040] |
| Kiểm tra đã lưu | Q có CPU2 PASS không nạp model, 774 unittest PASS và Ruff PASS. W chỉ đọc log, không tuyên bố tự chạy lại hay xác nhận chất lượng/latency. [W12-040] |
| W-E1-01: preflight chưa khớp notebook | Bốn layout PASS hiện thuộc notebook cũ; chạy lại CPU preflight và khoá hash bản cuối trước push. Hai hash cụ thể bên dưới. [W12-041] |
| W-E1-02: trần toàn job chưa được chặn | Notebook cell1 đặt timeout chỉ khi SMOKE; E1 có SMOKE=False nên timeout=None. Trần10.800giây trong plan chưa được thực thi ở wrapper. Giới hạn thời gian còn lại cho setup và mỗi subprocess; giữ watchdog30 từng mẫu; lưu phần đã hoàn tất khi hết ngân sách. [W12-041] |
| Quyền nguồn | Receipt22:54: dataset metadata acc5 PASS; acc6/7/8 nhận403. Quota cao hoặc CLI list thành công không chứng minh có quyền nguồn hay tài khoản rảnh. Kiểm đủ dataset/ASR/LLM trên tài khoản được chọn trước claim. [W12-042] |

Hash notebook/run: 5e23b2f91cfacd86208444849b3f647cdd722403f69692de6f0e38fe67c257b5.
Hash preflight: d3f8ab8d5c9fcc02fa9c6f7034e96cae265ad3fdcaac98b15c5c04d7a9079bdd.

reference_best_snapshot trong run là E5 lịch sử; không tự coi đây là chạy nhầm E5 vì runner đã bật MMR. Nên ghi rõ snapshot lịch sử và BEST hiện tại. BEST trong worktree train cũng là bản cũ; không dùng nó để đóng băng E1. [W12-039–040]

## Cách đọc kết quả đã định

Hai lần chạy trên **cùng152 nguồn**, không phải304 mẫu độc lập. Báo điểm từng lượt, chênh lệch paired, CI theo source ID, calls/state/transcript disagreement, timeout/error/empty và latency. SD hai điểm bằng |s1−s2|/√2 chỉ có một bậc tự do, không đủ ước lượng chính xác phương sai runtime. Bootstrap qua152 nguồn trả lời biến động theo mẫu, không thay thế nhiều lần chạy runtime. [W12-043; W12-019–021]

Giữ gate của Q: lệch protocol/hash hoặc execution error thì dừng mở bước sau; |Δ|≥2 điểm hay kết luận gate thay đổi thì điều tra phép đo trước. |Δ|<2 cũng phải báo disagreement, không gọi là phương sai bằng0. E1 không phải phép so cải tiến và không dùng để promote BEST. [W12-043]

## Tái tạo bằng phân tích file, từ repo chính

~~~python
import hashlib, json
from pathlib import Path
b = Path('outputs/kaggle/v12-q-e1-repeat-a152-01')
r = json.loads((b / 'run.json').read_text())
p = json.loads((b / 'preflight-ready.json').read_text())
h = hashlib.sha256((b / 'kernel/notebook.ipynb').read_bytes()).hexdigest()
print(h, r['notebook_sha256'], p['notebook_sha256'])
o = json.loads(Path('outputs/kaggle/v11-p-retrieval-a152-01/run.json').read_text())
for k in ('input_sha256', 'bundle_sha256', 'frozen_package_sha256',
          'frozen_source_sha256', 'runtime_reference', 'external_weights'):
    print(k, r[k] == o[k])
n = json.loads((b / 'kernel/notebook.ipynb').read_text())
print(''.join(n['cells'][1]['source']).split('with (WORK')[0])
~~~

Nguồn khác: cpu2/report.json, unittest-final.log, ruff-check.log, inventory-01/*-dataset-access-02.json bên trong thư mục E1; quota ở outputs/v12-w-e1/readiness/*-summary.json. Các snapshot sẽ cũ khi Q sửa file; phải kiểm lại hash trước khi áp dụng nhận xét.
