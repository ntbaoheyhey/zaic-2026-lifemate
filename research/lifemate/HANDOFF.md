# HANDOFF v8 Phiên P — ACTIVE
## Đang làm
Người dùng tiếp tục yêu cầu chạy; user_paused=false. P đã nối đánh giá và public main FT + ASR2 theo user-main-ft-submission-01; còn chờ export ready, không tạo job trùng hoặc chạm job R.
Chỉ thị mới: ưu tiên FLA conv + soft27,5 dự báo trên152; không chọn soft24 hay hạn mềm mới nếu điểm giảm. Grader A30 nhanh hơn T4 theo người dùng; hạn mềm là lưới an toàn, chưa có số A30.
Bảng so cặp tổng hợp: research/lifemate/v8-p-latency-results.md. GitHub có lỗi500 ngắt quãng nhưng push P47ebf4c đã thành công17:28; draft PR#7 đã ghi kết quả soft24.
Người dùng yêu cầu đồng bộ code để teammate cùng phát triển; phạm vi là nhánh chung + hướng dẫn, không chuyển giao phiên chạy. Tài liệu: docs/COLLABORATION.md.
P tiếp quản A/C theo codex-v8-P.md; user_paused=false. Lịch A mỗi giờ ACTIVE theo v8; lịch C đã được xóa sau khi gộp vào P, đối chiếu16:13.
Đã chuyển claim A/C→P, B→R giữ status/kernel; không poll hoặc chạm job R. Không có model process Mac đang chạy.
P1 soft24 full152 COMPLETE và loại:22,730263→21,181078, delta−1,549185 CI95[−4,786263;+1,579456], timeout10→0, P95 30,267403→24,059263giây;0lỗi,13zero-call. Không đánh đổi điểm lấy latency; journal đúng1row, claim acc3 done.
P2 FLA full152 COMPLETE:22,072368 so control22,730263, delta−0,657895 CI95[−1,973684;0],12timeout so10, P95 30,28238 so30,26740;0lỗi,11zero-call. Loại vì không tăng tốc; BEST giữ nguyên.
## BEST
C1+L3+E5+L5+ASR2 FP16 + LLM gốc giữ nguyên. Control Kaggle22,730263/152,10timeout,11zero-call,P95 30,267403giây; chưa qua cổng timeout≤3.
Dev-B2/6, validation0/2; chưa final_candidate. Không lấy số Mac hoặc smoke làm quyết định BEST.
## Đã xong
Đường nhận main FP16 private đã có: kiểm hash/base/checkpoint/tensor, stage trong Kaggle, giữ ASR2 và nguồn inference control.622unittest có data BTC, Ruff428file và preflight4 với metadata main tổng hợp PASS; chưa phải smoke model main. Chi tiết v8-p-main-submission-readiness.md.
Public main nhận snapshot đã đo riêng với authorization, không buộc nâng BEST; giữ kernel private, stage weights trong Kaggle và kiểm hash/source/runtime.624unittest với data BTC, Ruff429file và preflight4 với634input giả lập PASS; chưa tạo prediction main thật.
Đã sửa kernelspec Python3 của notebook probe vLLM để tránh lỗi trước khởi động; full615unittest có data BTC và Ruff422file PASS. Bản lỗi01 giữ nguyên; nếu thử lại dùng snapshot02 mới.
Soft27,5: bỏ co token32/giây; dự báo bước kế theo thời gian thực đo, trừ prefill lạnh đã cache; giữ token nếu còn kịp. Cho2giây hoàn tất plan đã sinh, giữ0,5giây ghi kết quả; hard30 không đổi. Full615unittest có data BTC +3test Torch không model, Ruff422file PASS; reporter tự loại mọi hạn mềm nếu delta điểm<0.
P0 đã merge deploy92056f3 và train521c866 vào nhánh autopilot; merge commit4c69296 đã push. Full599unittest/Ruff415file PASS.
PIPELINE-01 hoàn tất: public634 make_submission/validate PASS, người dùng đã nộp22,59;59timeout,58zero-call, không tuning public.
Notebook smoke5 acc5 COMPLETE: source/model/runtime trùng A0,5mẫu,0timeout,0lỗi,0zero-call; make_submission/validate PASS, không điền mẫu.
Docker outputs/release/pipeline-01/pipeline-01-chua-qua-cong-timeout.tar đã có SHA256/README; CPU2 và Kaggle smoke5 PASS theo C, gate vẫn FAIL.
Hai job vừa nhận được journal đúng một dòng trong experiments.jsonl và một summary mỗi run; claim đã done.
P1 full605unittest PASS; Ruff418file PASS. Watchdog hiện đã khôi phục call journal khi kill; không xóa call đã thực thi.
Reporter local đã nhận soft24 chỉ từ expected-package.json đúng hash trước upload; thay đổi khác vẫn bị từ chối. Full608unittest với data BTC và Ruff419file PASS; không sửa snapshot Kaggle.
Đã tích hợp commit train581a5b6 và deploy7d61049, giữ vai trò P khi giải xung đột; không sửa worktree R. README/CONTRIBUTING hướng về nhánh chung và PR riêng.
Kiểm cộng tác:605unittest với data BTC, Ruff418file, liên kết tài liệu và quét11file thay đổi PASS; đường dẫn lịch sử cũ giữ nguyên theo phạm vi code đã được người dùng làm rõ.
## Kế tiếp
Main: chờ R giao export/needs, kiểm run.json đồng nhất download-manifest conversion; finding đã ghi chung trong candidates.json. Chuẩn bị smoke20/full152 bằng scripts/prepare_merged_llm_audio.py, rồi public634 đúng main theo yêu cầu, không tự đổi BEST.
Ưu tiên FLA conv + soft27,5 dự báo full152: private acc2 version1 đã gửi16:55:58, quota21,74h/ước tính3h, preflight4 PASS. Source49e89c3 và snapshot control đóng băng; không sửa job soft24.
Tổ hợp27,5 phải có mean delta≥0, CI95lower>−1, timeout giảm≥3 hoặc P95 giảm≥2giây và giữ guard empty/timeout; kết quả24 không làm thay đổi snapshot27,5 đang chạy.
Đọc candidates.json của R theo thứ tự, tối đa2run/ứng viên; file đã có, chưa ứng viên. Main acc7 thuộc R; onboarding acc8 đã PASS theo HANDOFF R.
P2 vLLM02 COMPLETE nhưng loại: cài wheel/runtime, hash checkpoint và tensor PASS trênT4×2 FP16; engine quá90giây nên dừng cả process group, chưa sinh kết quả. Journal1row, claim acc8 done; không kéo dài giới hạn hoặc thử lại khi chưa có bằng chứng mới.
## Kaggle
Snapshot17:58: tổ hợp soft27,5 acc2 RUNNING17:58:08; kiểm tiếp từ18:08:08. Claims R đang ghi acc6 fastpair150, acc8 main-merge smoke và acc5 main-common smoke; P không poll/chạm R. Các job P cũ đã chốt.
Mỗi account một GPU job, mỗi phiên≤3claim, status cách≥10phút; mkdir lock và atomic claim trước push.
## Ngân sách
Quota lúc claim: acc5 còn26,60h cho FLA152/ước tính3h; acc3 còn22,03h cho soft20/ước tính1h, kiểm lại15:51 vẫn22,03h. Soft smoke đã dùng0,27h theo quota trước/sau, acc3 còn21,76h; FLA152 đã dùng1,12h theo quota trước/sau, acc5 còn25,48h; tổ hợp soft27,5 acc2 còn21,74h lúc claim.
Soft24 full152 acc3 dùng0,99h, còn20,77h; probe02 acc8 dùng0,12h, còn29,60h theo quota trước/sau. Reset07/11 07:00VN; chưa dùng thêm dev-B/validation.
## Reservation của phiên submission
PIPELINE-01 đã hoàn tất; không chạy lại634. BEST đổi mới làm PIPELINE-0N, tối đa2bản/ngày; Docker khi tăng≥2 hoặc final_candidate.
## Đã bỏ qua vì bị cấm
Không model Mac/dọn disk/helper/browser, không tuning public, không giả gate PASS, không portal/Drive hoặc tạo lịch mới.
## Việc người dùng làm
Share notebook/dataset PIPELINE-01, Docker smoke, flaconv-smoke03, FLA152 acc5, soft24-smoke20/full152 acc3, FLA+soft27,5 full152 acc2 và vLLM02 acc8 cho group Zalo AI Challenge 2026 quyền xem; giữ private.
Người dùng tự upload Docker; theo v8 BTC nhận tối đa2lần nộp solution, chỉ nộp bản tốt nhất. Acc6 đã được R kiểm lại và đang dùng; không yêu cầu người dùng kiểm lại.
