# HANDOFF — 2026-11-03T13:17:26+07:00, commit 4efc2bb
## Đang làm (task, bước, job đang chạy: PID, log, output, dự kiến xong)
Người dùng yêu cầu dừng. user_paused=true; không còn job model của public submission đang chạy; không tự tiếp tục.
Baseline pub-baseline-01 đã dừng tại 27/634 mẫu, exit 130; PID 96145/96146 đã xác minh và kết thúc.
Giữ nguyên prediction/trace/ASR dở; summary ở outputs/submissions/pub-baseline-01/summary.json. Không có file nộp baseline.
Không tự resume public hoặc tạo lại ToolEnv của mẫu đã thử; mọi lần tiếp tục cần yêu cầu mới từ người dùng và kiểm provenance.
Bản chính pub-c1-01 PASS 634/634: 37 timeout, 149 mẫu 0 call, 0 điền bổ sung; file và mô tả đã giao người dùng.
Người dùng đã tự nộp bản chính; điểm public 18,86000 được ghi trong public-submissions.md và journal public-leaderboard.
SLM tổng <6B đã được user xác nhận; pipeline khai báo 5.597.873.664 tham số. Không đổi cấu hình theo từng mẫu public.
Mac đã trả slot, các mục public đã bỏ khỏi queue nhưng lịch sử vẫn giữ. Không tự chạy job v4 dù slot rảnh.
Nhánh codex/lifemate-autopilot; draft PR #7 vào main. Dữ liệu qua LIFEMATE_DATA_ROOT; snapshot source-01 giữ nguyên.
## Cấu hình tốt nhất (controller, flags, model, adapter; điểm dev-A gold/audio)
Best C1+L3+E5: native, --block-repeated-calls, --fewshot-bank outputs/e5-fewshot-bank-v4-02, budget thêm 2048 token.
Model models/qwen3.5-4b-4bit, ASR models/qwen3-asr-0.6b-8bit; chưa adapter.
Gold 31,811821, timeout 5, P95 29,3629 s; audio 14,442356, timeout 8, P95 30,0176 s.
E5 giữ theo v4 delta +2,295844 ≥2; CI [−3,992899; 8,222144] cắt qua 0, không gọi là tăng có ý nghĩa thống kê.
G2 best chưa qua vì timeout 8 > baseline 4+3; audio/gold 45.40%. Dev-B và CUDA của E5 chưa đo.
CLI mặc định native, các flag tùy chọn tắt. C1 không L3/E5 dev-B 31,5 là số cũ, không gán cho best mới.
## Task đã xong (mỗi task một dòng, kèm kết quả chính)
T0: v4 gates và CLI native; legacy/v3 giữ nguyên. C1 được chốt bằng số cũ, không thêm dev-B.
T009 ASR train đã được chấp nhận: 1080 nguồn, 3516 audio; không chạy lại.
T1/G3 cũ giữ nguyên; E5 renderer mới ở outputs/e5-training-bundle-v4-01 có 2450 train +91 loss-heldout, cap 8072.
T2/E7 và L3 audio đã chấm, đều G2 fail timeout; E8 mất 19/46 gold-present, 331 gold-absent; E11 chưa đủ điều kiện.
T3 taxonomy đã có; E9 giảm 2,790831 điểm và timeout 6→13 nên discard.
T4 L3 giữ: gold +0,427632 và timeout 9→6; L4 không giảm latency nên discard, không thử kết hợp.
T8 E10 delta 0, CI [0;0], timeout 6→7 nên discard.
T8 E5 được giữ; E6 chỉ đổi model với cùng L3+E5, đạt 27,830514, delta −3,981307, timeout 5→10 nên discard.
T2 follow-up E5 audio đủ 152, exit 0 lúc 09:52:13 VN; summary research/lifemate/e5-audio-v4-summary.json và một journal row.
T5 BF16 và 4-bit LoRA đều lỗi Metal resource limit 499000 trước optimizer step đầu tiên; không adapter/checkpoint.
T6-K acc2/acc3 đã refresh cho E5, chỉ khác LR; smoke 50 update rồi main resume cùng epoch, chưa chạy GPU.
E5 bank02 có 530 trajectory train-only; bank01 sai phép đếm token đã bỏ, chưa từng chạy model.
ASR HF đã port giữ byte; tokenizer/processor/RoPE kiểm CPU. CUDA transcript parity vẫn chưa đo.
Docker linux/amd64 lifemate-c1l3e5:v4-01 đã build và kiểm offline CPU/meta; package outputs/deployment-c1l3e5-v4-01.
Bank portable giữ nguyên bytes, membership chỉ train (1081 ID gốc), không dev-B/validation.
Meta native: LLM 4539265536, ASR 782426112; source headers conservative tổng 5597873664, dưới 6B.
Loader khai báo bỏ 15 tensor MTP và buộc lm_head vào embedding; các key/shape còn lại khớp. Chưa load weights/forward CUDA.
Image đang dùng Torch fallback vì thiếu kernel nhanh; không suy latency GPU từ kiểm CPU.
## Task kế tiếp và hàng đợi job
Đã dừng theo người dùng; không chạy hàng đợi hoặc tự khôi phục. Giữ nguyên snapshot và các output đã có.
L5 đã preregister threshold 3 s = ceil(P75 2.427844 s) của 319 cached model turns E5; code đã staged, chưa tích hợp/chạy model.
L5 patch ở outputs/l5-prepared-v4-01/integration.patch; 3 test riêng và 313 tests hiện có xanh. Gate v4 latency cố định.
Chỉ áp patch sau khi có yêu cầu tiếp tục mới; kiểm base hashes rồi full tests/Ruff, không sửa snapshot source-01.
Renderer E5 tái dùng ASR/cache; base prompt và target cũ tái hiện đúng, target giữ nguyên, 1010 ví dụ quá cap bị loại nguyên mẫu.
Docker CPU/meta đã retokenize đủ2541 ví dụ với HF tokenizer; LoRA124 modules/16232448 params khớp, chưa load weights/forward/train.
Kiểm mới nhất: 319 unittest và 5 Torch CPU checks, Ruff xanh; Docker CPU/meta QA xanh, không phải model/GPU evaluation.
T12 báo cáo/checklist/PR cần đồng bộ các kết quả mới; không sửa journal lịch sử hoặc output cũ.
## Ngân sách (dev-B x/6, validation y/2)
Dev-B 2/6; validation 0/2, khóa tới T10 sau số CUDA. V4 controller rounds 4, discard liên tiếp 1/5.
Mỗi model run đúng một journal row, tối đa một summary; held-out reserve/journal trước chạy, giữ historical charges.
## Job Kaggle (job, tài khoản, trạng thái)
Chưa có CLI/credential; chưa upload/chạy GPU, chưa có results mới. Các gói C1+L3 cũ chỉ là đối chứng.
Acc1: t9-latency-c1l3/dataset-02 là đối chứng; acc5 hiện dùng kaggle/jobs/deploy-c1l3e5-v4-01/README.md.
Acc2/acc3: kaggle/jobs/t6k-lora-e5-main và t6k-lora-e5-lr5e5; dataset-02, 2450+91 ví dụ, chỉ khác LR.
Pin Transformers5.13.0/PEFT0.18.1; cùng GPU/dtype/version. Checkpoint đã finished không được restart.
Acc4 chờ adapter; acc6 dự phòng. Credential luôn ngoài repo; tài liệu chỉ dùng nhãn acc1–acc6.
Converter public chỉ điền ID ngoài completed selection có run.json/paired traces; không điền từ run đang dở.
EntryPoint nhận flat/nested input, chỉ ToolEnv mở environment; output result/submission.jsonl, watchdog 30 s và offline.
Acc5 E5 package có 52 file pins, 530 ví dụ train-only; input riêng 152 dev-A/534 audio, chưa upload hoặc chạy GPU.
## Đã bỏ qua vì bị cấm (mục 1.2)
Không merge/force-push, chi tiền, thêm model/data ngoài allowlist, helper/AI khác hoặc nộp portal.
Heartbeat một giờ đã được user cho phép; lịch cũ 30 phút vẫn PAUSED. Không thêm lịch hoặc backup định kỳ.
Hiện user_paused=true theo yêu cầu dừng mới nhất; heartbeat phải tôn trọng pause và không tự resume.
## Việc người dùng làm sau
Chỉ dùng gói đúng cấu hình và private trên Kaggle; kết quả về outputs/kaggle/<job-id>/results/ để chấm local.
Docker đã build không đồng nghĩa T9/T11 đạt; cần GPU thật, quality gates, validation và đối chiếu schema BTC trước nộp.
