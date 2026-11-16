## PIPELINE-01 và đánh giá LLM fast — 2026-11-04T14:13:31+07:00

Public A0 đã PASS634/634,0 điền mẫu,59 timeout,58 mẫu không call; người dùng nộp đạt22.59000 nhóm SLM lúc14:05:49, tăng3.72000 so pub-l5-01. Bản giữ ASR fine-tune vòng2 FP16 và LLM gốc; vẫn chưa qua cổng timeout. Không tuning theo public.

LLM fast đạt18,051901/152, giảm4,678363 so control22,730263; CI95[−11,312226;1,780154]. Timeout giảm10→2 nhưng chất lượng không đạt, loại; BEST/ngân sách giữ nguyên. Hai run đã chấm provenance và ghi journal, claim done. Notebook tái chạy và smoke5 preflight4 PASS,555 unittest/Ruff374 PASS; claim acc5 trước push. Docker C in_progress14:04.

## Tạm dừng theo người dùng — 2026-11-04T12:44:50+07:00

Phiên A và đúng lịch A mỗi giờ đã PAUSED. Không hủy job Kaggle hoặc giải phóng claim. A0 trial acc3 và A2 fast retry03 acc2 giữ trạng thái ghi nhận gần nhất; không poll mới khi dừng. PIPELINE-01 chưa hoàn tất, BEST vẫn C1+L3+E5+L5+ASR2 FP16 + LLM gốc, control22,730263/152 và10 timeout: chưa qua cổng timeout. Chỉ tiếp tục v7.3 sau khi người dùng yêu cầu.

## Tiếp tục A và có mốc Kaggle — 04/11/2026 11:52 VN

Control BEST ASR2 FP16 + LLM gốc đạt22,730263 điểm trên152 dev-A audio Kaggle T4×2,10 timeout,0 lỗi, P9530,267403giây. Provenance đã kiểm; đây là mốc so cặp, chưa qua gate public. Một journal và summary đã lưu, C nhận control qua cuda.json; BEST/ngân sách không đổi.

LLM fast PEFT checkpoint131 đã push private trên acc2 lúc11:49:23 sau claim atomic, quota22,85h và preflight4 PASS; nguồn control private đọc được trực tiếp, chỉ upload adapter nhỏ. RUNNING11:49:25, cap3h. Trial public acc3 còn RUNNING11:46:21. Lịch A cũ mỗi giờ ACTIVE; phiên A tiếp tục theo lệnh mới. Mọi model chạy Kaggle; chưa có điểm A2 hoặc submission trial hoàn tất.

## Tạm dừng theo người dùng — 2026-11-04T10:42:54+07:00

Phiên A và lịch A đã tạm dừng; các job Kaggle tiếp tục, claim đang chạy giữ nguyên. Control acc1 và trial acc3 lần cuối RUNNING lúc10:32; chưa có kết quả mới. Helper A2 hỗ trợ chọn acc1–acc7 (commit a07dbb8), 549 unittest và Ruff PASS. Chưa push A2, BEST/ngân sách giữ nguyên.

## Cập nhật v7.2 — 04/11/2026 10:16 VN

Pool acc1–acc7 dùng chung bằng claim atomic, tối đa3 tài khoản/phiên; không đọc accounts.json cũ. A đã kiểm token/CLI/quota cả7; B giữ claim kiểm CPU/GPU acc6–acc7 nên A không tạo smoke trùng. Control ASR2 acc1 và trial acc3 RUNNING lúc10:11; BEST chưa đổi, dev-B2/6 và validation0/2.

LLM fast checkpoint131 đã lấy bằng key chủ sở hữu theo phép người dùng, chỉ61,96MiB adapter và hồ sơ; không tải model9GB. Gói PEFT kiểm hash/tensor16.232.448 tham số bổ sung, preflight4 PASS, chờ A1 và chọn account theo v7.2 trước push. Full549 unittest và Ruff370 file PASS.

# LifeMate — báo cáo v7 Phiên A, 2026-11-04T08:52:13+07:00

## Public thử được người dùng cho phép — 04/11/2026

Người dùng yêu cầu khởi tạo submission và xác nhận bỏ gate cho đúng một bản thử private ASR2 trên acc3. Smoke20 đã hoàn tất:3 timeout/20, P9530,298935giây, không lỗi thực thi; gate vẫn chưa đạt. Job v7-a-pub-asr2-trial-01 đã push private version1 lúc08:51:27 ngày04/11, Kaggle báo RUNNING lúc08:51:28. Dataset READY; remote notebook private đã xác minh. Job tự smoke5 rồi full634, giữ model/source/runtime/watchdog30; chưa có file nộp. Code có543 unittest và Ruff lint/format PASS, preflight4 PASS. A đã lưu state/HANDOFF và dừng, user_paused=true; job remote tiếp tục, lịch A vẫn PAUSED.

Phiên A đã dừng theo người dùng; lịch cũ A đã PAUSED. Từ follow-up mới, mọi model run chuyển lên Kaggle: A acc1, B acc2/acc4/acc5, C acc3; Mac chỉ làm việc hỗ trợ. Số Mac dưới đây giữ làm lịch sử, mọi quyết định giữ/bỏ tiếp theo phải so cùng T4×2, FP16 và phiên bản pip. Chưa chạy control Kaggle mới.

Yêu cầu public ASR2 trong `outputs/handoff/public-requests.json` đã chuyển sang running-authorized-ungated-trial, A tiếp quản trên acc3 theo người dùng; C không tạo trùng. Acc3 còn26,86 giờ trước push; trial T4×2/FP16 có giới hạn7 giờ. Giữ nguyên117 mẫu public Mac đã dừng. CPU kiểm tokenizer hoàn tất5.082 chuỗi, không lệch token/decode. Dev-B/validation không phát sinh charge.

BEST mới **C1+L3+E5+L5+ASR2** đạt **18,283873 audio** trên cùng152 dev-A, tăng **+3,465577** so L5. CI95 **[−1,732340;8,958893]** còn qua0; giữ theo nhánh tăng≥2 điểm. Timeout **1→2**, empty đủ điểm **5→4**, P95 **28,0554→27,3591 giây**. Đây là số đo Mac, chưa chứng minh CUDA/A30.

ASR là Qwen3-ASR-0.6B fine-tune epoch2, MLX8; LLM Qwen3.5-4B MLX4 chưa fine-tune. LLM, prompt, bank và cờ không đổi, nên gold giữ bằng chứng **32,425856**. Hash, pin, licence và tensor đã kiểm; tổng bảo thủ **5.471.715.840**, dưới6B. Cả hai BEST đã đồng bộ; training_render_needed=false.

| Thí nghiệm v7 | Gold | Audio | Delta audio / timeout | Quyết định |
|---|---:|---:|---|---|
| ASR FT vòng1 | Không đổi | 17,521075 | +2,702780 /5 | Bỏ, vượt guard timeout |
| A4 current-read prompt | 31,644215 | 13,870614 | −0,947682 /1 | Bỏ |
| ASR2 epoch2 | Không đổi | 18,283873 | +3,465577 /2 | Giữ |
| E5a / E13 | Chưa chạy | Chưa chạy | Kế thừa ASR2, mỗi lần một yếu tố | Tạm dừng; chuyển Kaggle khi tiếp tục |
| LLM fine-tune nhanh B | Chưa đo | Chưa đo | Artifact, tokenizer parity và train-only đã kiểm | Tạm dừng; chờ kaggle_source và control acc1 |

ASR2 ASR-only: CER **12,871473%**, recall tên **17/26**, P95 **1,912602 giây**; đã qua filter control. [Summary agent](v7-a1-asr2-agent-audio-summary.json) và journal chứa đúng một kết quả cho run audio152.

Public hiện có pub-l5-01 PASS634,5 timeout,149 mẫu0call. **pub-asr2-01 đã dừng theo người dùng ở117/634 lúc06:39**, giữ output và không resume; chưa tạo submission. Smoke ASR2 đã COMPLETE và chưa qua gate; người dùng cho phép riêng trial634 bỏ gate, đã RUNNING trên acc3. Mọi bản khác vẫn cần gate đúng cấu hình/GPU/runtime. Xem public-submissions-kaggle.md; điểm public không dùng tuning.

Dev-B **2/6**, validation **0/2**; ASR2 đủ điều kiện xác nhận dev-B nhưng chưa charge. Validation chỉ sau B hoàn tất train và A3 đã đo hết; BEST chưa là final_candidate. Code B/C đã hợp nhất bằng merge không xung đột;531 unittest với DATA_ROOT và Ruff lint/format toàn repo PASS trước commit. Draft PR#7 giữ mở, không merge main.

Người dùng tiếp tục giữ notebook/dataset private, Share group Zalo AI Challenge2026 quyền xem; tự nộp portal khi có public PASS. Chưa khẳng định mốc BTC chưa xác minh. Các phần dưới là lịch sử tại thời điểm v6/v5/v4, không thay thế BEST hiện tại.

---

# Lịch sử v6, Mac và Kaggle

## Cập nhật v6 đầu ngày 04/11/2026

Kiểm quota khóa bổ sung do người dùng cung cấp lúc 01:52:41 VN ngày 04/11: GPU đã dùng 0,00/30h, còn 30,00h; TPU còn 20,00h; reset 07/11 lúc 07:00 VN. Không lưu key, không thêm tài khoản hay gửi job.

[Prompt v6](codex-mega-prompt-v6.md) đã hợp nhất công việc Mac và Kaggle trên `codex/lifemate-autopilot`, tiếp tục [draft PR #7](https://github.com/ntbaoheyhey/zaic-2026-lifemate/pull/7). Nhánh CUDA đã merge bằng merge commit; journal và HANDOFF CUDA giữ nguyên làm lịch sử. Các mục v5/v4 phía dưới là ảnh chụp lịch sử, không phải phân công hiện tại.

BEST vẫn là **C1+L3+E5+L5**, gold **32,425856**, audio **14,818296** trên 152 dev-A; timeout **1/152**, P95 **28,0554 giây** trên Mac. Hai model đang dùng là Qwen3.5-4B MLX 4-bit và Qwen3-ASR-0.6B MLX 8-bit, chưa dùng trọng số fine-tune. Chưa có bundle cuối đã đạt gate CUDA.

| Task | Đã đo hoặc thực hiện | Chưa biết / quyết định |
|---|---|---|
| A | Hợp nhất nhánh CUDA, giữ lịch sử; tải kết quả cũ còn thiếu | Hoàn tất phần dọn/hợp nhất |
| B | ASR hoàn tất 396 update trên 3.166 audio train; loss-heldout 0,739245 → 0,516233; gộp FP16 đã kiểm từng lớp | CPU đủ 152 mẫu/534 audio: CER 14,0972%, WER 23,2403%, tên/chuỗi 15/26, số 14/17. Còn gate MLX và agent audio; BEST chưa đổi |
| B2 | Thêm task theo yêu cầu; checkpoint PhoWhisper-medium và Whisper turbo đã ghim/hash, adapter đối chiếu control và B đã có test | Chờ B và reservation Mac được trả; Gipformer còn cần kiểm tensor/backend Mac. Không có CER mới, không thay model trong pipeline |
| C | Hai smoke đủ 5 update, loss hữu hạn: cap6144 trung vị 149,370 giây/update; cap8072 178,685 giây/update | Hai continuation private acc2/acc4 gửi 00:32, LR 1e-4, FLA 0.6.0, T4×2/FP16; đã RUNNING. Chưa có adapter được heldout chọn; acc5 tiếp tục pipeline chính khi cần |
| C6 | Exporter CPU kiểm gộp LoRA từng lớp, chuyển MLX 4-bit cùng cấu hình control; resume giữ best qua phiên | Chưa gộp/chạy chất lượng LLM fine-tune trên Mac |
| D | Cache 20 mẫu: 9 timeout, P95 30,285 giây, 20 mẫu không call, proxy 0 so Mac cùng ID 15; convolution 2 mẫu: 2 timeout, P95 30,278 giây | Trượt gate. Đã tìm lỗi EOS khiến sinh thêm lượt hội thoại, sửa backend và kiểm test; smoke EOS mới đã gửi private acc3 lúc 01:54:53. Chưa qua cổng CUDA public, chưa suy tốc độ A30 |
| E | R1 gold delta −0,111975, CI95 [−1,489567; 1,381130] | Loại, không chạy audio; E5a/E13 giữ sau ưu tiên fine-tune |

ASR fine-tune CPU float32 có CER thấp hơn control MLX8 **6,5737 điểm phần trăm**, WER thấp hơn **13,2914 điểm phần trăm**, recall tên/chuỗi tăng từ **11/26 lên 15/26** và số từ **13/17 lên 14/17**. Tiền tệ giảm **3/3 xuống 2/3**. Cùng đủ 152 ID và 534 audio, không thiếu lượt; backend/precision khác nên đây là diagnostic chất lượng, chưa chứng minh gate MLX hay điểm agent. P95 CPU **13,9020 giây** không được so trực tiếp với P95 MLX. Kết quả duy nhất ở `outputs/v6-asr-ft-cpu-152-01/summary.json`; không train lại ASR.

Hai run CUDA mới đã tải, kiểm provenance, chấm cùng ID Mac và có đúng một dòng journal mỗi run. Lượt convolution đầu hết 900 giây trong bước biên dịch; lượt thứ hai chạy được nhưng 2/2 timeout. Cache20 có 26/33 lượt sinh bị parser từ chối vì suffix thừa: model chỉ khai báo EOS end-of-text còn tokenizer dùng EOS end-of-turn. Backend giờ dùng hợp hai EOS khi sinh và chỉ bỏ EOS ở cuối khi decode, giữ nguyên parser nghiêm ngặt, prompt, tool policy và watchdog 30 giây. Đây là sửa lỗi runtime có bằng chứng; hiệu quả CUDA mới chưa đo. Snapshot mới v6-cuda-eos-s2-01 đã qua bốn preflight và gửi private acc3 lúc 01:54:53; kiểm status từ 02:04:53. Chỉ sau smoke đạt mới chạy 20 rồi xét 152.

B2 chỉ đề xuất người dùng duyệt khi CER ứng viên chưa fine-tune thấp hơn ASR fine-tune ở B ít nhất **2 điểm phần trăm** và recall tên cao hơn. Adapter lưu thêm hai bộ ASR filter với control/B, gồm P95; đề xuất không tự cấp phép thêm vào `configs/models.json`, fine-tune hay chạy agent audio. Dữ liệu, trọng số và kết quả từng mẫu giữ ngoài Git trong `outputs/model-research/`.

Kiểm tra hiện tại: **457 unittest đạt** với `LIFEMATE_DATA_ROOT`, thêm **2 test Transformers trên CPU đạt**, Ruff lint và format toàn repo đạt. Test xác nhận ngưỡng 2 điểm, recall tăng nghiêm ngặt, cùng đủ 152 ID, B đã hoàn tất và supervisor/reservation hợp lệ. Đây là kiểm logic, chưa chứng minh chất lượng hoặc khả năng inference của các ứng viên mới.

Quota GPU CLI lúc 01:49 ngày 04/11: acc1 dùng **5,96h**, còn **24,04h**; acc2 **2,58h/27,42h**; acc3 **1,30h/28,70h**; acc4 **1,69h/28,31h**; acc5 **0,98h/29,02h**. Acc2/acc4 vẫn tiêu quota khi chạy; reset 07/11 07:00 VN. State giữ lần kiểm và `next_status_after` riêng từng job, status cách ít nhất 10 phút. Dev-B vẫn **2/6**, validation **0/2**.

Khuyến nghị hiện tại: tiếp tục giữ BEST để đối chứng, chưa chọn bản nộp cuối từ loss/smoke. Job submission Mac đang giữ reservation; phiên này chạy làn CPU ASR theo ngoại lệ mới và xử lý Kaggle; mọi MPS job chờ reservation released. Người dùng mở Share của hai notebook/dataset đã gửi link trong chat, thêm group Zalo AI Challenge 2026 quyền xem, giữ private. Không chờ chia sẻ để chạy. B2 chưa có phép đo để đề xuất tích hợp.

Suy luận từ smoke: nhanh ceil(1.044/8) = 131 update ×149,370/3600 = **5,435 giờ**; chính ceil(2.450/8) = 307×178,685/3600 = **15,238 giờ**, chưa gồm setup, eval và I/O. Mỗi nhánh đã xong 5 update trước continuation. Giờ thiết bị cho hai T4 gấp đôi; quota phải đọc API. Cả hai lưu checkpoint mỗi 5 update, heldout mỗi 50 và dừng sau ba lần loss không cải thiện. Phiên chính giới hạn 39.600 giây rồi resume acc5 cùng GPU/dtype/version/hash.

FT1 mới ở state dạng chờ adapter được heldout chọn; chưa đổi BEST. Khi có adapter: CPU merge kiểm từng lớp, MLX4 và đếm tensor, đo ASR-only audio, LLM-only gold/audio và FT1 audio trên Mac. BEST mới đã qua gate sẽ tự tạo tối đa hai public/ngày; Kaggle cần đúng cấu hình/GPU qua đủ 152 dev-A (≤3 timeout, delta Mac ≥−1), còn lại dùng quy trình Mac. Người dùng tự nộp portal.

## Lịch sử v5 — Phiên 2 (Mac)

Phiên 2 đã tiếp tục ngày 03/11/2026 theo [prompt v5](codex-mega-prompt-v5-phien2.md), trên nhánh codex/lifemate-autopilot và [draft PR #7](https://github.com/ntbaoheyhey/zaic-2026-lifemate/pull/7). Phiên 1 phụ trách Kaggle, CUDA, LoRA, validation và bundle cuối. Không merge, force-push, chi tiền hoặc nộp portal.

## Thí nghiệm v5

Audio là thước đo chính, đối chứng là best hiện tại trên cùng 152 ID. Giữ khi delta và cận dưới CI95 đều dương, hoặc delta ít nhất 2 điểm; empty giảm tối đa 2 mẫu, timeout tăng tối đa 3. Controller được lọc gold theo v4; nếu gold qua với CI lower >0, audio chấp nhận delta ít nhất −1. Latency-only cần CI lower >−1 và timeout giảm ít nhất 3 hoặc P95 giảm ít nhất 2 giây, giữ guard empty/timeout. M3 không thay thế phép đo CUDA.

| Task | Đã đo hoặc thực hiện | Quyết định |
|---|---|---|
| M0 | 325 unittest và Ruff xanh; state còn 11 khóa, lịch sử v4 lưu nguyên vẹn | Hoàn tất |
| Smoke và chuyển đổi v5 | Bốn smoke ASR đều qua; chuyển original ASR sang bf16 đúng pin; smoke agent 01 bị CLI từ chối trước load, smoke 02 qua 10/10 | Chỉ kiểm vận hành, không chọn chất lượng từ smoke |
| M1 | CER 20,6708%; WER 36,5317%; mất 15/26 slot tên/chuỗi, ASR P95 1,8631 giây | Giữ ưu tiên M2; A5 đã có, A4 chưa đủ bằng chứng |
| M2 control 8-bit | 152 mẫu/534 audio; CER 20,6708%, recall tên/chuỗi 11/26, P95 1,7761 giây | Khớp transcript E5 534/534; control cho A1–A3 |
| A1 bf16 | CER 20,6176%, WER 36,2171%, recall tên/chuỗi 11/26, P95 2,8282 giây | Qua ASR filter; cần M3 agent audio |
| A2 context 2048 ký tự | CER 20,5705%, recall tên/chuỗi 13/26, P95 3,1548 giây | Loại vì P95 tăng hơn1 giây; kiểm context512 |
| A2 context 512 ký tự | CER 22,3103%, recall tên/chuỗi 14/26, P95 2,3322 giây | Loại vì CER tăng; M3 chỉ thử A1 bf16 |
| M3 agent audio với A1 bf16 | 15,911654; delta +1,469298; CI [−0,768405; 4,147165]; timeout 9 | Loại theo v5: gain dưới 2 và CI lower không dương; BEST không đổi |
| M4 L5 gold | 152 mẫu, 32,425856; delta +0,614035, CI [0; 1,622807]; timeout 5→1, P95 29,3629→27,6988 giây | Qua latency gold; chỉ diagnostic, cần full audio trước khi đổi BEST |
| M4 L5 audio | 14,818296; delta +0,375940, CI [0; 1,127820]; timeout 8→1, P95 30,0176→28,0554 giây | Giữ theo v5 latency; BEST thành C1+L3+E5+L5 |
| M7 R1 smoke | 10/10 hoàn tất, 0 timeout/lỗi thực thi, actual calls khớp; 5 event gom read | Qua kiểm vận hành; full gold 152 đang chạy, chưa quyết định chất lượng |
| M6 chuẩn bị E5a | 530 ví dụ train với T009 ASR; max 892 token, giữ call/result/ranking | Chưa chạy agent |

[BEST.json](BEST.json) là cấu hình chuẩn để Phiên 1 đóng gói. Best hiện tại là C1+L3+E5+L5: gold 32,425856; audio 14,818296; 1 timeout audio, P95 28,0554 giây. L5 giữ vì giảm timeout với CI lower >−1; CI lower của delta điểm bằng 0 nên không gọi là tăng điểm có ý nghĩa thống kê. Prompt không đổi, training bundle hiện tại vẫn khớp. Dev-B 2/6; validation 0/2 thuộc Phiên 1.

## Kết quả CUDA

Đã đọc journal CUDA gồm 13 run: tám K3 lỗi, bốn K1 lỗi và K5 smoke hoàn tất. K1 smoke mới nhất lỗi watchdog, chưa có memory observation để kết luận là OOM. K5 chạy 5 update FP16 trên T4 trong 31,89195 giây, peak 2,03759 GiB; adapter có 5.046.272 tham số được kiểm từ tensor header. Chưa có CER/recall hoặc phép đo quality/latency inference đầy đủ. Adapter PEFT đã có local nhưng evaluator Mac hiện chỉ nạp checkpoint MLX đầy đủ, còn TransformersASR yêu cầu CUDA; chưa có đường CPU/MPS/MLX adapter đã kiểm. Phiên 1 tiếp tục train và đánh giá CUDA, Mac chưa đánh giá checkpoint smoke này.

Notebook baseline do người dùng gửi (version 11) đã hoàn tất 634 public samples với 132 timeout (20,82%), 0 execution errors và 0 unknown states; latency_passed=false. Notebook dùng Qwen3-4B với baseline controller, khác BEST Mac Qwen3.5-4B/native/E5, và chỉ thấy GPU 0 dù runtime cấp hai T4. SUBMISSION_READY xác nhận file hợp lệ, không xác nhận latency đạt. Chỉ đọc cấu hình và tổng hợp vận hành; không xem prediction public hoặc dùng số này để chọn policy. BEST Mac vẫn chưa phải bản đã chứng minh đạt trên CUDA.

## Bằng chứng để chọn M7

Rà lại output E5 đã hoàn tất, không chạy thêm model: gold có 0/471 lượt sinh bị cắt và audio có 0/441. Chưa có lý do tăng giới hạn token. Trên 24 mẫu thuộc nhóm mất điểm "khác" của M1, audio có 18 mẫu thiếu write và 12 mẫu lệch argument không fuzzy; các dấu hiệu có thể trùng nhau và chưa chứng minh nguyên nhân. Chỉ một mẫu trong nhóm này có argument optional thừa, nên chưa ưu tiên thêm một policy loại optional.

M1 đã thấy 22 mẫu audio không gọi tool trong khi gold có call đều kết thúc bằng văn bản không rỗng, không lỗi parser hoặc cắt output. E15 chưa đủ bằng chứng. Lỗi reference đã có phản hồi yêu cầu lấy ID từ tool đọc; không thêm một nhắc lại tương tự khi chưa thấy cơ chế mới.

Theo yêu cầu mới soi và thử xử lý timeout, đã kiểm đúng một mẫu dev-A bị timeout ở cả E5 và M4 audio. ASR làm mất điều kiện thời gian; controller còn bỏ các đề xuất read tiếp theo sau mỗi observation barrier, buộc model sinh lại. Rà aggregate trên E5 cho thấy cơ hội gom read có tham số đã được grounding ở 12 mẫu audio/13 lượt và 14 mẫu gold/16 lượt. Đây là cơ hội tĩnh, không phải phép đo chất lượng hoặc tốc độ.

R1 được chuẩn bị riêng với cờ mặc định tắt `--batch-grounded-reads`: chỉ tiếp tục chuỗi tool có kind=read, đủ argument required và reference đã có trước lượt sinh; vẫn dừng trước write, ID mới, tool không khả dụng, result lỗi hoặc chưa xong. Mọi actual call, giới hạn call và deadline được giữ. Sau khi M4 kết thúc, đã xác minh PID thoát và base/patch hash rồi tích hợp R1. Bộ 361 kiểm thử đầy đủ (11 mới) và Ruff đều qua; source không bị sửa trong lúc M4 chạy. Smoke R1 đã qua 10/10 với 5 event gom read và không timeout/lỗi thực thi; full gold v4 iteration đang chạy. Chỉ xác nhận audio theo v5 controller nếu qua. E13/E5a còn trong queue; lỗi ASR chưa được giải quyết và không dùng transcript gold để tự vá input.

## Kết quả đã đo

Best làm việc hiện tại là **C1+L3+E5+L5** sau M4; bảng v4 bên dưới là lịch sử, chưa phải bản nộp đã xác minh trên CUDA. Điểm là proxy nội bộ trên 152 dev-A, không phải leaderboard. CLI mặc định native nhưng flag tùy chọn vẫn tắt; best cần explicit L3 và bank-v4-02 với budget thêm 2048 token.

| Cấu hình | Gold /100 | Audio /100 | Timeout M3 | P95 M3 giây | Kết luận |
|---|---:|---:|---|---|---|
| Baseline | 16,217105 | 7,719298 | Gold 12; audio 4 | Gold 30,0255; audio 24,5846 | Control |
| C1 native | 29,088346 | 14,098884 | Gold 9; audio 8 | Gold 30,0214; audio 30,0188 | Promote theo v4; G2 chưa qua |
| C1+L3 | 29,515977 | 14,427831 | Gold 6; audio 8 | Gold 29,9205; audio 30,0193 | Control của E5 |
| C1+L4 | 29,351504 | Chưa đo | Gold 9 | Gold 30,0843 | Discard, không cải thiện latency |
| C1+L3+E9 | 26,725146 | Chưa đo | Gold 13 | Gold 30,0223 | Discard |
| C1+L3+E10 | 29,515977 | Chưa đo | Gold 7 | Gold 28,4831 | Discard, delta 0 |
| **C1+L3+E5** | **31,811821** | **14,442356** | Gold 5; audio 8 | Gold 29,3629; audio 30,0176 | **Best gold; G2 fail timeout** |
| E6 Qwen3-4B, cùng L3+E5 | 27,830514 | Chưa đo | Gold 10 | Gold 30,0289 | Discard |

E5 được giữ theo nhánh v4 **delta ≥2**: +2,295844, CI [−3,992899; 8,222144]. CI cắt qua 0 nên không gọi là tăng có ý nghĩa thống kê. Empty mất một full-score, nằm trong guard tối đa hai; timeout 6→5. Có 22 mẫu tăng và 22 mẫu giảm; 19 state fixes và 16 regressions.

E6 chỉ đổi model, giữ bank và flags; delta −3,981307, CI [−10,660858; 2,447173], timeout 5→10 vượt guard +3. Giữ E5. V4 controller rounds **4**, discard liên tiếp **1/5**; không dùng plateau v3.

Audio E5 hơn baseline +6,723058, CI [1,424342; 11,506501], nhưng G2 fail vì 8 timeout >4+3. So C1+L3 audio chỉ +0,014525, CI [−4,152690; 4,167030]; chưa có bằng chứng tăng audio đáng tin cậy. Audio/gold 45,40%, ASR vẫn là nút thắt. Không gán điểm C1/C1+L3 cho E5.

C1 không L3/E5 có dev-B gold 31,5 so baseline 24,518939; đó là số lịch sử. Best E5 chưa có dev-B hoặc CUDA. G1 v3 fail latency được giữ nguyên; quyết định v4 promote C1 dùng số cũ, không chạy lại model.

Luật v4 giữ khi delta và CI lower đều dương, hoặc delta ≥2; empty giảm tối đa hai mẫu, timeout M3 tăng tối đa ba. P95 M3 chỉ cảnh báo. Latency-only cần CI lower >−1 và timeout giảm ≥3 hoặc P95 giảm ≥2 giây, đồng thời giữ các guard. Các hàm/decision legacy và v3 không bị xóa.

Nguồn: [E5 gold](e5-v4-summary.json), [E5 audio](e5-audio-v4-summary.json), [E6](e6-v4-summary.json), [L3](l3-v4-summary.json), [regate](v4-regate.json).

## Dữ liệu và training

G3 cũ đã qua với 3389 train +162 loss-heldout, cap 8072 và completion-only loss. T009 được chấp nhận: 1080 nguồn, 3516 audio; không chạy lại ASR. Training và few-shot chỉ từ original train; outputs/splits.json giữ nguyên.

Bank E5-v4-02 có 530 trajectory, loại 54 loss-heldout, 75 chuỗi quá bốn call và 421 ví dụ quá 896 token. Bank-01 bị bỏ vì đếm nhầm mapping tokenizer; chưa model nào dùng bank đó. Token-only audit 152 dev-A đều chọn ba ví dụ, max thêm 2047 token; đây không phải model evaluation. Inference luôn giữ nguyên call/result trong ví dụ và không thực thi demonstration trên ToolEnv của mẫu.

Cả BF16 và 4-bit LoRA smoke trên Mac đều lỗi Metal resource limit 499000 trước optimizer step đầu tiên. Không có adapter/checkpoint hoặc số tốc độ bước/loss để suy epoch. Job CUDA acc2/acc3 đã chuẩn bị cho cấu hình C1+L3 cũ; renderer E5 mới đã chuẩn bị tại outputs/e5-training-bundle-v4-01: 2450 train +91 loss-heldout, giữ cap8072 và nguyên target cũ, không ASR/replay/model mới. 1010 ví dụ vượt cap sau thêm demonstrations được loại nguyên mẫu. Docker CPU/meta retokenize toàn bộ2541 ví dụ và xác minh LoRA124 modules/16232448 tham số; không load weights hoặc train. T7/G4 chưa qua, tối đa ba lần điều chỉnh nếu không đạt.

E8 đã ghi 19/46 gold-present slot bị mất và 331 gold-absent; E11 không đủ điều kiện vì nhóm số/tiền/ngày không lớn nhất. Không chạy lại ASR chỉ vì lỗi vệ sinh log cũ.

## Deployment và Kaggle

Package best E5: outputs/deployment-c1l3e5-v4-01, image local lifemate-c1l3e5:v4-01. Docker linux/amd64 đã build, mở entrypoint và kiểm dependency/hash/meta offline được. **Chưa load trọng số hoặc forward trên CUDA; chưa đạt T9/T11.** Xem [hướng dẫn deployment](../../docs/deployment.md).

EntryPoint nhận input flat/nested, giữ nguyên thư mục cung cấp và chỉ tạo alias thư mục. Chỉ ToolEnv mở environment, đúng một instance/mẫu. Watchdog 30 giây giữ actual calls; hash không biết sau timeout không được bịa. Public/private không tự retry/resume. Source chạy ngoài container phải khớp package; provenance nằm trong run.json, một summary cho model run.

Bank portable giữ nguyên bytes ví dụ; membership chỉ chứa original train (1081 ID), không dev-B/validation. Code và checkpoint pin theo allowlist. CPU/meta xác nhận 723 tensor LLM khớp trực tiếp, một tied head và 15 tensor MTP bị loader khai báo bỏ qua; mọi key/shape còn lại khớp. ASR khớp 612 tensor. Native unique parameters: LLM 4539265536 + ASR 782426112 = **5321691648**; conservative headers **5597873664**, dưới 6B và LLM dưới 5B.

ASR frontend đã đối chiếu với Qwen gốc: 78 câu tokenizer và bốn waveform tổng hợp khớp token IDs/mask/frame hợp lệ; FFT lệch tối đa khoảng 1,94e-5. RoPE khớp trong các ca đã kiểm. CUDA transcript parity/quality vẫn chưa đo. Image hiện dùng Torch fallback do thiếu fast-path FLA/causal-conv1d; không suy latency GPU từ kiểm CPU.

| Tài khoản | Job | Trạng thái |
|---|---|---|
| acc1 | t9-latency-c1l3, dataset-02 | Đối chứng C1+L3, cần cập nhật theo E5 |
| acc2 | t6k-lora-e5-main, dataset-02 | E5 renderer, smoke50 rồi resume một epoch, chưa train |
| acc3 | t6k-lora-e5-lr5e5, dataset-02 | Chỉ đổi LR5e-5, cần cùng GPU/dtype/version acc2 |
| acc4 | Adapter evaluation | Chờ adapter thật |
| acc5 | deploy-c1l3e5-v4-01 | Best E5, package+bank train-only và input riêng 152 dev-A/534 audio, chưa upload/chạy GPU |
| acc6 | Dự phòng | Chưa giao |

Ở lần kiểm v4 trước khi chia phiên, chưa có Kaggle CLI/credential hoặc results. Hiện Phiên 1 phụ trách phần này; trạng thái mới nằm trong mục Kết quả CUDA phía trên. Dataset/notebook/output phải private, credential ngoài repo; chỉ nhãn acc1–acc6 trong tài liệu. Notebook acc5 mới đọc package/model từ input read-only và dùng PYTHONPATH, tránh copy thêm trọng số; giữ Torch/NumPy GPU-compatible có sẵn, ghi versions thực tế. Xem [README acc5](../../kaggle/jobs/deploy-c1l3e5-v4-01/README.md).

## Hàng đợi, ngân sách và giới hạn

Public C1 đã hoàn tất 634/634 và người dùng tự nộp; không dùng public prediction hoặc điểm để chọn thay đổi. pub-baseline-01 đã dừng tại 27/634, giữ output dở và đánh dấu abandoned-by-user; không resume. M4 gold/audio đã hoàn tất và L5 được giữ. R1 được ưu tiên tiếp theo theo yêu cầu xử lý timeout; kế thừa L5 từ BEST rồi chỉ thêm cờ gom read. PID và trạng thái sống được kiểm bằng scripts/job_status.py. Snapshot public source-01 được giữ nguyên.

L5 đã preregister ngưỡng 3 giây = ceil(P75 2,427844) của 319 cached turns E5. Code đã tích hợp sau khi kiểm base hashes, test/Ruff xanh và gold smoke 10/10 hoàn tất. Full gold được khôi phục từ 14 cặp prediction/trace nguyên vẹn và đã hoàn tất 152 mẫu, không sửa provenance. Kết quả chỉ có hai mẫu tăng điểm, không có mẫu giảm; CI lower bằng 0, không gọi là cải thiện điểm có ý nghĩa thống kê. Sau gold sẽ chạy full audio; gate lựa chọn là v5 latency trên audio.

Dev-B **2/6**, validation **0/2**. Validation khóa tới T10 có số CUDA thật, tối đa hai ứng viên, mỗi ứng viên một lần audio và không chỉnh sau kết quả. Mọi historical charges/provenance giữ nguyên; mỗi model run một journal row và tối đa một summary.

Bản code R1 mới nhất đã qua 361 unittest với LIFEMATE_DATA_ROOT và Ruff lint/format. Các kiểm tra không chứng minh điểm model hoặc tốc độ GPU. HANDOFF tối đa 60 dòng, state cập nhật atomic. [Checklist](../../docs/submission-checklist.md) còn các bước CUDA, quality, validation, Docker/scorer BTC và nộp do người dùng thực hiện.

## Bảng lịch sử tại thời điểm báo cáo v4

Bảng dưới giữ nguyên decision của 97 dòng tại thời điểm báo cáo v4, gồm audit, reservation, smoke, lỗi và kết quả âm. Các dòng v5 được thêm ở cuối journal; không sửa 99 dòng lịch sử đầu phiên. Dấu — nghĩa là không có score scalar trực tiếp. Gold replay 100 chỉ kiểm scorer/runtime. Kết luận hiện hành nằm trong bảng và summary phía trên.

| ID | Partition | Decision gốc | Score ghi trực tiếp |
|---|---|---|---:|
| p0-cache-parity-01-cached | dev-A | investigate | — |
| p0-cache-parity-01-uncached | dev-A | investigate | — |
| P0-gold-replay-A-01 | dev-A | pass-audit | 100.000000 |
| P0-gold-replay-B-01 | dev-B | pass-audit | 100.000000 |
| p0-cache-parity-02-cached | dev-A | pass-parity | — |
| p0-cache-parity-02-uncached | dev-A | pass-parity | — |
| P0-control-dev-A-gold-01 | dev-A | reference | 16.217105 |
| E0-noop-dev-A-01 | dev-A | diagnostic-reference | 7.236842 |
| E1-native-smoke-01 | dev-A | superseded-implementation | — |
| E1-native-smoke-02 | dev-A | operational-pass | — |
| P4-training-partition-01 | train | prepared | — |
| P4-gold-trajectories-01 | train | gold-prepared | — |
| E1-native-parity-01 | dev-A | parity-pass | — |
| E1-native-dev-A-gold-01 | dev-A | not-promoted-latency | 29.088346 |
| E2-ask-continues-smoke-01 | dev-A | operational-pass | — |
| P4-loss-mask-audit-01 | synthetic-no-contest-data | training-integration-required | — |
| E2-ask-continues-dev-A-gold-01 | dev-A | discard | 16.217105 |
| P4-completion-loader-audit-01 | train | loader-audited | — |
| E3-recheck-empty-done-smoke-01 | dev-A | operational-pass | — |
| P4-slot-audit-implementation-01 | synthetic-tests | prepared | — |
| E3-recheck-empty-done-dev-A-gold-01 | dev-A | discard | 16.217105 |
| A0-E1-v3-regate-01 | dev-A | promoted-under-v3-latency-rule | 29.088346 |
| L-analysis-01 | dev-A | analysis-complete | — |
| L1-token-audit-02 | dev-A | analysis-complete | — |
| L1-compact-spec-smoke-01 | dev-A | smoke-complete | — |
| P4-exclusive-end-loss-01 | train-synthetic-cpu | implementation-verified | — |
| G1-pair-reservation-implementation-01 | synthetic-state | implementation-verified | — |
| P4-training-asr-preflight-01 | train-metadata | ready-for-queued-model-run | — |
| P4-gold-export-audit-01 | train | gold-export-audit-pass | — |
| CUDA-latency-preparation-01 | dev-A-preparation-only | prepared-not-executed | — |
| P4-ASR-augmentation-implementation-01 | train-implementation-only | implemented-tested-not-run | — |
| L1-compact-spec-dev-A-gold-01 | dev-A | discard | 26.296992 |
| E2n-smoke-01 | dev-A | crash-smoke-pass | — |
| P4-ASR-export-audit-implementation-01 | none-synthetic | implementation-tested-not-executed-on-ASR | — |
| E2n-dev-A-gold-01-user-pause-01 | dev-A | interrupted-user-pause | — |
| P5-LoRA-static-plan-01 | none-header-only | static-plan-complete-training-not-started | — |
| E2n-dev-A-gold-01-resume-01 | dev-A | resume-same-provenance | — |
| P5-checkpoint-storage-01 | synthetic-CPU | implementation-tested | — |
| RESUME-0-T001 | synthetic-CPU | resume-authorized-and-trainer-library-tested | — |
| E2n-dev-A-gold-01-resume-02-T002 | dev-A | resume-same-provenance | — |
| T004-E9-preparation-01 | original-train-aggregate-and-synthetic-cpu | prepared-WAITING-source-in-use | — |
| T006-E10-implementation-01 | none-cpu-synthetic | implemented-default-off-cpu-verified | — |
| E2n-dev-A-gold-01 | dev-A | discard | 29.088346 |
| T004-E9-integration-01 | cpu-only-implementation | implemented-default-off | — |
| E3n-smoke-01 | dev-A | crash-smoke-pass | — |
| T006-E10-parent-schema-preparation-02 | CPU-synthetic-only | prepared-awaiting-source-release | — |
| T012-P5-trainer-CPU-01 | synthetic-CPU | trainer-complete-CPU-only | — |
| E3n-dev-A-gold-01 | dev-A | discard | — |
| G1-baseline-C1-dev-B-gold-01-reservation | dev-B | reserved-before-either-run | — |
| G1-control-dev-B-gold-01-reservation | dev-B | reserved-not-started | — |
| G1-C1-dev-B-gold-01-reservation | dev-B | reserved-not-started | — |
| G1-control-dev-B-gold-01-launch-01 | dev-B | detached-started-not-evaluated | — |
| T005-E9-skip-01 | dev-A | skip-after-v3-plateau | — |
| G1-control-dev-B-gold-01 | dev-B | reference-complete-g1-pending | 24.518939 |
| G1-control-P95-definition-01 | dev-B | aggregate-timing-definition-corrected | — |
| G1-C1-dev-B-gold-01-launch-01 | dev-B | detached-started-not-evaluated | — |
| T006-E10-parent-schema-integration-03 | none (synthetic CPU tests) | integrate-default-off-parent-schema-correction | — |
| P4-train-ASR-01-launch-01 | train | detached-started-completion-pending | — |
| G1-C1-dev-B-gold-01 | dev-B | g1-failed-relative-latency | 31.500000 |
| G1-baseline-C1-dev-B-gold-01-decision-01 | dev-B | G1-FAIL-retain-C1-risk-no-default-switch | — |
| P4-train-ASR-01 | train | complete-verified | — |
| T007-E10-skip-01 | dev-A | skip-after-v3-plateau | — |
| T011-G2-audio-preparation-01 | dev-A-metadata | prepared-not-evaluated | — |
| G2-control-dev-A-audio-01-reservation-01 | dev-A | reserved-before-launch | — |
| G2-control-dev-A-audio-01-launch-01 | dev-A | detached-started-completion-pending | — |
| T014-CUDA-bundle-c1-03 | dev-A-preparation-only | superseded | — |
| T014-CUDA-bundle-c1-04 | dev-A-preparation-only | verification-rejected | — |
| T014-CUDA-bundle-c1-05 | dev-A-preparation-only | verification-rejected | — |
| T014-CUDA-bundle-c1-06 | dev-A-preparation-only | ready-not-executed | — |
| G1-recheck-v2-01 | none-existing-artifacts-only | G1-fail-relative-latency-reconfirmed | — |
| ORCH-v2-preparation-01 | none-existing-artifacts-only | ready-for-manual-start-not-launched | — |
| G1-v4-decision-01 | existing-metrics-only | promote-C1-under-v4-score-rule | — |
| G3-v4-final-01 | original-train-only | G3-pass | — |
| G2-control-dev-A-audio-01 | dev-A | audio-control-reference | 7.719298 |
| E7-C1-dev-A-audio-smoke-v4-02 | dev-A-smoke10 | crash-smoke-pass-with-one-timeout | — |
| E7-C1-dev-A-audio-01 | dev-A | G2-fail-timeout-guard | 14.098884 |
| L3-v4-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
| L3-v4-dev-A-gold-01 | dev-A | keep-latency-improvement | 29.515977 |
| L4-v4-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
| L4-v4-dev-A-gold-01 | dev-A | discard-no-latency-gain | 29.351504 |
| LoRA-bf16-smoke-v4-01 | train | failed-Metal-resource-limit | — |
| LoRA-4bit-smoke-v4-01 | train | failed-Metal-resource-limit-move-training-to-Kaggle | — |
| E9-v4-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
| E9-v4-dev-A-gold-01 | dev-A | discard-score-regression-and-timeouts | 26.725146 |
| E10-v4-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
| E10-v4-dev-A-gold-01 | dev-A | discard-no-score-gain | 29.515977 |
| L3-v4-audio-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
| L3-v4-dev-A-audio-01 | dev-A | G2-fail-timeout-guard | 14.427831 |
| E5-v4-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
| E5-v4-dev-A-gold-01 | dev-A | keep-v4-delta-at-least-two | 31.811821 |
| E6-v4-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
| E6-v4-dev-A-gold-01 | dev-A | discard-score-and-timeout-regression | 27.830514 |
| E5-v4-audio-smoke-01 | dev-A-smoke10 | crash-smoke-pass | — |
| pub-c1-smoke-01 | public_test | reserved-crash-smoke-only | — |
| pub-c1-smoke-02 | public_test | reserved-crash-smoke-only | — |
| pub-c1-01 | public_test | reserved-public-submission | — |
| E5-v4-dev-A-audio-01 | dev-A | G2-fail-timeout-guard | 14.442356 |
