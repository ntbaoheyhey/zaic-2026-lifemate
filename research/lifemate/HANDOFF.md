# HANDOFF v8 Phiên P — ACTIVE
## Đang làm
Người dùng yêu cầu đồng bộ code để teammate cùng phát triển; phạm vi là nhánh chung + hướng dẫn, không chuyển giao phiên chạy. Tài liệu: docs/COLLABORATION.md.
P tiếp quản A/C theo codex-v8-P.md; user_paused=false. Lịch A mỗi giờ ACTIVE theo v8; lịch C đã được xóa sau khi gộp vào P, đối chiếu16:13.
Đã chuyển claim A/C→P, B→R giữ status/kernel; không poll hoặc chạm job R. Không có model process Mac đang chạy.
P1 soft24-smoke20 COMPLETE/PASS vận hành:0/20 timeout,0lỗi,1zero-call,P95 24,0536giây; cùng20 control22,5→17,5điểm,timeout2→0. Chưa giữ vì cần152; journal đúng1row.
P2 flaconv-s20-03 COMPLETE, provenance PASS: điểm22,5/20,1timeout,0lỗi,0zero-call; cùng20 control2timeout, P95 30,2674→28,8386giây. Chạy full152 kế tiếp.
## BEST
C1+L3+E5+L5+ASR2 FP16 + LLM gốc giữ nguyên. Control Kaggle22,730263/152,10timeout,11zero-call,P95 30,267403giây; chưa qua cổng timeout≤3.
Dev-B2/6, validation0/2; chưa final_candidate. Không lấy số Mac hoặc smoke làm quyết định BEST.
## Đã xong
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
FLA152 đã gửi private acc5 version1 lúc15:44:03, tối đa3giờ GPU; RUNNING lúc16:15:39. Claim acc8 cũ released vì thiếu quyền đọc nguồn private, không có kernel đã gửi ở acc8.
Soft24 full152 đã gửi private acc3 version1 lúc16:17:23, quota21,76h/ước tính3h; preflight4 và source/model/runtime PASS. So cặp theo latency CI95lower>−1 và timeout giảm≥3 hoặc P95 giảm≥2giây, giữ guard empty/timeout.
Đọc candidates.json của R theo thứ tự, tối đa2run/ứng viên; file đã có, chưa ứng viên. Main acc7 thuộc R; onboarding acc8 đã PASS theo HANDOFF R.
P2 probe vLLM0.25.0: code wheel-only, pin model/runtime, FP16/T4×2, deadline90giây kill cả process group. Full610unittest và Ruff422file PASS; preflight4 PASS, claim acc2 quota21,75h/ước tính0,25h.
## Kaggle
Snapshot16:28: P FLA152 acc5 running, soft24 full152 acc3 running, vLLM probe acc2 submitted16:28:36; R giữ acc7/main,acc8/ASR-context,acc6/fastpair. P chỉ đọc claims, không poll job R; R đã xác nhận lại GPU acc6.
Mỗi account một GPU job, mỗi phiên≤3claim, status cách≥10phút; mkdir lock và atomic claim trước push.
## Ngân sách
Quota lúc claim: acc5 còn26,60h cho FLA152/ước tính3h; acc3 còn22,03h cho soft20/ước tính1h, kiểm lại15:51 vẫn22,03h. Soft smoke đã dùng0,27h theo quota trước/sau, acc3 còn21,76h; FLA152 chưa terminal.
Reset07/11 07:00VN; chưa dùng thêm dev-B/validation.
## Reservation của phiên submission
PIPELINE-01 đã hoàn tất; không chạy lại634. BEST đổi mới làm PIPELINE-0N, tối đa2bản/ngày; Docker khi tăng≥2 hoặc final_candidate.
## Đã bỏ qua vì bị cấm
Không model Mac/dọn disk/helper/browser, không tuning public, không giả gate PASS, không portal/Drive hoặc tạo lịch mới.
## Việc người dùng làm
Share notebook/dataset PIPELINE-01, Docker smoke, flaconv-smoke03, FLA152 acc5, soft24-smoke20 và soft24-full152 acc3 và probe vLLM acc2 cho group Zalo AI Challenge 2026 quyền xem; giữ private.
Người dùng tự upload Docker; theo v8 BTC nhận tối đa2lần nộp solution, chỉ nộp bản tốt nhất. Acc6 đã được R kiểm lại và đang dùng; không yêu cầu người dùng kiểm lại.
