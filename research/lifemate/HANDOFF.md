# HANDOFF v8 Phiên P — ACTIVE
## Đang làm
Người dùng yêu cầu đồng bộ code để teammate cùng phát triển; phạm vi là nhánh chung + hướng dẫn, không chuyển giao phiên chạy. Tài liệu: docs/COLLABORATION.md.
P tiếp quản A/C theo codex-v8-P.md; user_paused=false. Lịch A mỗi giờ ACTIVE theo v8; lịch C PAUSED, đã gộp vào P.
Đã chuyển claim A/C→P, B→R giữ status/kernel; không poll hoặc chạm job R. Không có model process Mac đang chạy.
P1 đã thêm soft-deadline-seconds mặc định tắt, gồm ASR, thu token budget theo thời gian còn lại, giữ watchdog30 và call thực; đang chuẩn bị smoke20.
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
Đã tích hợp commit train581a5b6 và deploy7d61049, giữ vai trò P khi giải xung đột; không sửa worktree R. README/CONTRIBUTING hướng về nhánh chung và PR riêng.
Kiểm cộng tác:605unittest với data BTC, Ruff418file, liên kết tài liệu và quét11file thay đổi PASS; đường dẫn lịch sử cũ giữ nguyên theo phạm vi code đã được người dùng làm rõ.
## Kế tiếp
FLA152 đã có claim acc8; trước bước tiếp theo phải đối chiếu claim/kernel và provenance, không claim/push trùng. Soft24-smoke20 còn chuẩn bị; việc đồng bộ GitHub không push job Kaggle mới.
Soft smoke PASS thì chạy152, so cặp control theo latency CI95lower>−1 và timeout giảm≥3 hoặc P95 giảm≥2giây, giữ guard empty/timeout.
Đọc candidates.json của R theo thứ tự, tối đa2run/ứng viên; file đã có, chưa ứng viên. Main acc7 thuộc R; onboarding acc8 đã PASS theo HANDOFF R.
P2 kiểm wheel vLLM/SGLang hỗ trợ Qwen3.5 hybrid T4 FP16; chỉ thử nếu khởi động<90giây và vừa2T4.
## Kaggle
Snapshot local lúc cập nhật: P claim FLA152 acc8; R main acc7 running và ASR-context acc5 claimed; acc6 unavailable. Không đổi claim trong việc cộng tác GitHub.
Mỗi account một GPU job, mỗi phiên≤3claim, status cách≥10phút; mkdir lock và atomic claim trước push.
## Ngân sách
Quota acc1 còn21,49h, acc5 còn26,60h sau smoke; GPU thực theo chênh quota0,30h và0,27h, precision0,01h. Kiểm lại trước claim.
Reset07/11 07:00VN; chưa dùng thêm dev-B/validation.
## Reservation của phiên submission
PIPELINE-01 đã hoàn tất; không chạy lại634. BEST đổi mới làm PIPELINE-0N, tối đa2bản/ngày; Docker khi tăng≥2 hoặc final_candidate.
## Đã bỏ qua vì bị cấm
Không model Mac/dọn disk/helper/browser, không tuning public, không giả gate PASS, không portal/Drive hoặc tạo lịch mới.
## Việc người dùng làm
Share notebook/dataset PIPELINE-01, Docker smoke và flaconv-smoke03 cho group Zalo AI Challenge 2026 quyền xem; giữ private.
Người dùng tự upload Docker; theo v8 BTC nhận tối đa2lần nộp solution, chỉ nộp bản tốt nhất. Acc6 cần kiểm quyền GPU/phone.
