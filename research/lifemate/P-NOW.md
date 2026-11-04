# P-NOW — v9 ACTIVE, 2026-11-04T22:42:49+07:00
## Việc đang làm
User đã resume;user_paused=false;đúng lịch A hiện có ACTIVE mỗi giờ. INBOX mới đã nhận;S lo main+E5 public634,không tạo trùng.
V1 xong:merge train952938a,disk_guard18a7cee;AGENTS14dòng;disk≈510GiB,NORMAL;2Docker images.
V2 fix34b1ce7 đã push;CPU2 exactpip+CLI frozen thật+preflight4 PASS. Retry01 setup/02CLI lỗi trước inference;đã journal,không có điểm.
V4 summary:v9-p-mac-controls-summary.json;gold32,250418/0timeout/21zero;audio17,881161/1timeout/21zero. Audio lock thiếu lúc kết thúc,đãaudit;chỉscreening.
## Job P đang mở
V2 retry03 SUBMITTED 2026-11-04T21:20:02+07:00,acc2 quota20.70h;private,T4×2/FP16,cap3h;smoke20×2 rồi audio152×2.
Notebook heyu96/notebook-zaic26-v9-p-main-pair-a152-03; RUNNING lúc 2026-11-04T22:41:56+07:00; status tiếp 2026-11-04T22:51:56+07:00
Dataset private đãready;payload/tar local đã dọn saupush,có tombstone+uploaded-manifest;không tải weights main.
notebookSHA c9ec3433f59a9a17d0070b68ed22f1c652260f6cb31b38e91f58ffc1fdc6d16b;CPU2/preflight4 PASS;run.json tại outputs/kaggle/v9-p-main-pair-a152-03
V5 Mac v9-p-repair-mac-gold152-01 RUNNING 1/152 lúc2026-11-04T22:42:49+07:00;PID84243,deadline 2026-11-05T00:42:33+07:00;timeout60,control V4 cùng nền.
## Quyền nguồn và tài khoản
Main export nguồnacc8 đọc được từacc1–4,6 sau user share group;acc6 đọc được cảASR2nguồnacc5.
Acc6/1/3 do S giữ public634;P giữacc2 quota20,70h lúc21:18;inventory rảnh,nguồn main+ASR PASS. Không đụng S/R.
ASR riêngacc5/7/8 RUNNING,đã ghi claimunknown;không sửa/cancel. Rfastpairacc6done theo claim19:36;không poll R.
Evidence nguồn/inventory: outputs/kaggle/v9-p-account-check-02;kiểmclaim trước mọi push,không chạm S/R.
## Bước kế tiếp
Theo dõi Kaggle cách≥10phút và V5 repair;chấm so cặp control Mac gold;không đổi rules,giữ khóa≤2h.
V2 retry03 đã push acc2 lúc21:20;poll đầu21:30, sau mỗi≥10phút;payload/tar đã dọn, có manifest+sha+tombstone.
V3 chỉ tạo634 nếu mainFS0 thắng E5;S phụ trách E5. Chỉ nâng BEST theo luật giữ Kaggle;không tuning public.
V5 context200 loại:16,107124 vs17,881161,Δ−1,774037;0timeout/20zero;P_result đã giao R. Repair16995bd đang gold;full672+Ruff PASS.
## Số liệu chốt
BEST C1+L3+E5+L5+ASR2+LLMgốc:Kaggle22,730263/152,10timeout,11zero-call,P9530,267403;timeoutgateFAIL;public22,59;BESTkhôngđổi.
Maincheckpoint000200 verified4.539.265.536tensor,tổngASR5.477.274.112,124lớp;metadata candidates.submission_requests.verified_export.
Loại FLA+soft27,5−1,99;soft24−1,55;FLAriêng−0,66;vLLMstartup>90s;fastFT. Không đánhđổi điểm lấy latency;A30chưađo.
Dev-B2/6,validation0/2;chưa final_candidate;chỉtrainfull khi đúng lệnh người dùng.
Scripts theo dõi: outputs/kaggle/v9-p-status-v3.local.py <job> (guard10min);terminal→v9-p-download.local.py,chỉ file nhẹ;score scripts/score_paired_main_audio.py.
Mac xong→outputs/v9-p-finish-mac.local.py <job>;so cặp outputs/v9-p-compare-mac.local.py <job> <control> asr-context|repair;P_result ghi locked/atomic.
Sau repair gold: chấm control v9-p-best-mac-gold152-02;tiếp audio qua outputs/v9-p-repair-launch.local.py audio,khóa≤2h. Không kết thúc khi job P còn chạy.
