# HANDOFF v8 Phiên P — ACTIVE
## Đang làm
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
P1 full605unittest PASS; Ruff đang chốt. Watchdog hiện đã khôi phục call journal khi kill; không xóa call đã thực thi.
## Kế tiếp
Claim theo quota cao nhất đủ estimate+3giờ, preflight4 rồi push private FLA152 và soft24-smoke20 trên hai account khác nhau; không sửa snapshot cũ.
Soft smoke PASS thì chạy152, so cặp control theo latency CI95lower>−1 và timeout giảm≥3 hoặc P95 giảm≥2giây, giữ guard empty/timeout.
Đọc candidates.json của R theo thứ tự, tối đa2run/ứng viên; hiện chưa có file. Main acc7 và onboarding acc8 thuộc R.
P2 kiểm wheel vLLM/SGLang hỗ trợ Qwen3.5 hybrid T4 FP16; chỉ thử nếu khởi động<90giây và vừa2T4.
## Kaggle
Pool acc1–acc8; acc6 unavailable. P hiện không có claim running sau khi chốt smoke; R giữ acc7/acc8.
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
