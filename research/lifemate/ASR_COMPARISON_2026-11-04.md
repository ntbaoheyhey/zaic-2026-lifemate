# Thí nghiệm thay ASR — 04/11/2026

Người dùng giao fine-tune PhoWhisper-medium, Whisper turbo và Gipformer để sau đó tạo ba submission, mỗi lần chỉ thay ASR của pipeline đang dùng ASR2. Đây là task riêng trên nhánh `codex/asr-model-comparison`; không tiếp quản lịch P/R, đổi BEST hoặc nộp portal.

## Lọc giới hạn tham số

Giữ Qwen3.5-4B gốc của PIPELINE-01. Dùng số đếm bảo thủ trong `configs/models.json`: **4.659.865.088** tham số cho LLM, thay vì làm tròn thành 4 tỷ. Giới hạn tổng là **nhỏ hơn** 6.000.000.000.

| ASR | Checkpoint | Số tham số | Tổng với LLM | Kết luận |
|---|---|---:|---:|---|
| PhoWhisper-medium | `vinai/PhoWhisper-medium` | 763.857.920 theo cấu hình HF; thường được gọi ~769M | 5.423.723.008 | Giữ |
| Whisper turbo | `openai/whisper-large-v3-turbo` | 808.878.080 theo metadata safetensors | 5.468.743.168 | Giữ |
| Gipformer 1.5 | `g-group-ai-lab/gipformer1.5-68M-rnnt` | 69.651.511 đã kiểm trên GPU, gồm 68.625.511 trainable và 1.026.000 CTC đóng băng | 4.729.516.599 | Giữ |
| ASR2 đối chứng | Qwen3-ASR-0.6B đã FT | 938.008.576 theo registry bảo thủ của nhóm | 5.597.873.664 | Giữ nguyên |

Trainer đếm lại các tham số thực tế trước train. Với Whisper, kiểm cả trường hợp giữ adapter rời; export cuối merge vào trọng số gốc. Không dùng số bit lượng tử hóa để giảm số tham số. Gipformer có thể chứa thêm projection chỉ phục vụ loss huấn luyện; toàn bộ model được đếm, không trừ phần này để qua giới hạn.

Nguồn sơ cấp:

- [VinAI PhoWhisper](https://github.com/VinAIResearch/PhoWhisper), [cấu hình PhoWhisper-medium](https://huggingface.co/vinai/PhoWhisper-medium/blob/55a7e3eb6c906de891f8f06a107754427dd3be79/config.json).
- [Whisper turbo chính thức](https://huggingface.co/openai/whisper-large-v3-turbo), [metadata checkpoint](https://huggingface.co/api/models/openai/whisper-large-v3-turbo).
- [Gipformer chính thức](https://github.com/ggroup-ai-lab/gipformer), [config Gipformer 1.5](https://huggingface.co/g-group-ai-lab/gipformer1.5-68M-rnnt/blob/dd9227dcd8705c13f33bdbe59728d546ab94480f/config.json).

## Dữ liệu và phương pháp

Tái dùng đúng dataset private `thanhthanh0217/dataset-zaic26-v7-b-asr2-epoch-01`. Không dựng lại split. Manifest SHA256:

`0f47bb1bf49a868255cef12d4542a2b71fd63974872e6ab2308be1b2d488426b`

- Train: 972 nguồn, 3.166 audio; heldout: 108 nguồn, 350 audio. Kiểm nguồn và audio bytes không giao nhau, kiểm toàn bộ file theo manifest.
- Không dùng public/dev-A/dev-B/validation để train hoặc chọn checkpoint. Không đưa gold transcript vào pipeline inference.
- Hai epoch, 792 optimizer update, effective batch 8, seed 2026 cho cả ba. Không bỏ hoặc cắt mẫu âm thầm.
- Whisper: LoRA rank8, alpha16, dropout0,05 trên q/v projection encoder và decoder, LR1e-4.
- Gipformer: fine-tune toàn bộ RNN-T bằng loss pruned của icefall, LR1e-5. Không áp LoRA của Transformer lên kiến trúc RNN-T.
- Cùng T4, GPU0, AMP FP16, greedy decode. LR warmup40 update và linear decay. Phương pháp cập nhật khác nhau theo kiến trúc được ghi rõ; không gọi đây là so sánh kiến trúc thuần túy với hyperparameter đã tối ưu ngang nhau.
- Chọn epoch đã train có WER heldout thấp nhất; CER phá hòa. Đo cả model gốc trước FT. Dùng NFC, chữ thường, bỏ dấu câu, không mở rộng số. Loss của các kiến trúc khác nhau không dùng để xếp hạng model.
- Kiểm trước GPU: cả 3.516 transcript vừa context Whisper; tối đa120 token PhoWhisper và112 token turbo. Không tải weights về máy phát triển.

`MODE="preflight"` và `MODE="full"` dùng cùng notebook và cùng trainer. Full luôn chạy preflight hai optimizer update, dùng audio ngắn/dài nhất và các mẫu đầu theo thứ tự shuffle của train, kiểm gradient/giới hạn tham số, export và nạp lại model để nhận dạng. Sau đó khôi phục tham số/seed trước train chính thức. Nếu preflight lỗi thì không vào vòng train dài.

Whisper bắt đầu AMP loss scale128. Khi gradient tràn, giảm scale một nửa và chạy lại đúng batch, khôi phục RNG và buffer, không tăng optimizer step hoặc bỏ mẫu. Giới hạn16 lần thử lại; lỗi loss thật hoặc gradient vẫn không hữu hạn sẽ dừng và giữ checkpoint gần nhất. Có regression test cho trường hợp hồi phục và trường hợp vượt giới hạn retry.

## Tài nguyên Kaggle

Tất cả private, group **Zalo AI Challenge 2026** được cấp Editor; mỗi tài khoản một GPU job. Quyền Viewer riêng được thêm cho tài khoản chạy khi cần đọc input private. Account Vy vẫn để sau theo yêu cầu trước đó.

| Model | Notebook | Account |
|---|---|---|
| PhoWhisper | `[Notebook]ZAIC26_ASR_PhoMedium_FT` | acc5 |
| Whisper turbo | `[Notebook]ZAIC26_ASR_WhisperTurbo_FT` | acc7 |
| Gipformer1.5 | `[Notebook]ZAIC26_ASR_Gipformer15_FT` | acc8 |

Code-only dataset: `[Dataset]ZAIC26_ASR_Compare_v1`. Tên đều dưới 50 ký tự. Các revision upstream, config và source hash được ghim trong package. Icefall source Apache-2.0 được đóng gói cùng LICENSE; symlink được giải quyết trước upload trên Windows.

Gipformer dùng Python3.11/Torch2.8 + các CUDA12.8 wheel k2/kaldifeat đúng ABI trong venv riêng, không sửa Python hệ thống của Kaggle. AMP bắt đầu loss scale1,0 như recipe icefall. Checkpoint có thêm head CTC: giữ nguyên đầy đủ trọng số, đóng băng head này và tối ưu RNN-T; vẫn tính head vào audit tham số và export. Whisper dùng runtime Kaggle đã ghim và Transformers5.13/PEFT0.18.1. Khác biệt stack train này phải được ghi lại khi diễn giải tốc độ; bước đo pipeline sau vẫn giữ runtime LLM nguyên trạng.

Quota phải đọc trường `seconds` thô từ API. SDK hiện có lỗi làm 30 giờ thành phần dư 6 giờ khi serialize timedelta; không dựa vào chuỗi đó để phân account. Kiểm cả inventory job đang chạy trước push. Claims ở máy này không khóa được các phiên trên máy khác.

## Output và bước so sánh tiếp theo

Trong `asr-comparison/`: `preflight.json`, `provenance.json`, `baseline-metrics.json`, `history.json`, `summary.json`, prediction heldout private, checkpoint resume và `best-runtime/ASR_RUNTIME.json`. Chỉ `summary.training_completed=true` và đủ792 bước mới được coi là FT hoàn tất.

Nếu dừng giữa chừng, attach output trước đó làm input và đặt `RESUME` tới thư mục chứa `resume/` cùng `best-runtime/` nếu đã chọn epoch. Không tự restart từ đầu hoặc đổi provenance. Budget trainer9 giờ, session tối đa12 giờ; checkpoint mỗi100 update và sau mỗi epoch.

Sau khi cả ba xong: đối chiếu WER/CER trước/sau, rồi chạy smoke tích hợp từng ASR. Với Gipformer cần adapter runtime native hoặc export ONNX phù hợp để giữ nguyên stack LLM; không chỉ đổi đường dẫn của backend Qwen. Giữ Qwen3.5-4B, prompt, few-shot bank, tool controller, thứ tự mẫu, precision và watchdog30 giây cố định; chỉ thay ASR. Tạo ba submission riêng và lưu hash/provenance. Người dùng sẽ lần lượt nộp; không tự nộp portal. ASR WER tốt hơn chưa đảm bảo điểm hành động cao hơn, nên xếp hạng cuối bằng pipeline score cùng timeout/latency.

## Lần khởi chạy đầu

- [PhoWhisper-medium](https://www.kaggle.com/code/thanhthanh0217/notebook-zaic26-asr-phomedium-ft), notebook v1, khởi chạy19:11 VN. Log đã có hai preflight optimizer update hữu hạn.
- [Whisper turbo](https://www.kaggle.com/code/hoangan269/notebook-zaic26-asr-whisperturbo-ft), notebook v1, khởi chạy19:11–19:12 VN.
- [Gipformer1.5](https://www.kaggle.com/code/gianghuongtruong/notebook-zaic26-asr-gipformer15-ft), notebook v2, chạy lại sau khi preflight v1 phát hiện head CTC chưa được dựng. V1 dừng trước vòng train chính; không bỏ qua trọng số để tiếp tục.
- [Dataset mã nguồn](https://www.kaggle.com/datasets/thanhthanh0217/dataset-zaic26-asr-compare-v1): Whisper giữ snapshot version1; Gipformer v2 dùng package đã sửa (dataset version3). Resume phải dùng đúng source/config hash của job trước, không tự chuyển sang package mới nhất.

Hai notebook Whisper v1 sau đó dừng ở các full update đầu vì scale FP16 mặc định quá cao. Bản v2 dùng dataset version4, có cùng-batch AMP retry và preflight đại diện ở trên. Không hủy hoặc chạy lại Gipformer v2 đang hoạt động. Các lần lỗi được lưu lịch sử riêng; không tính là fine-tune hoàn tất.

Kiểm CPU cuối: **634 unittest PASS** trên Python3.11 có data BTC, gồm10 test ASR comparison/AMP. 3.516 transcript vừa decoder; 106 file Python trong archive icefall đã compile; hash package/cell notebook/tên/private đều qua kiểm. Ruff các file thay đổi PASS, format toàn repo333 file PASS. Lint mặc định toàn repo còn lỗi E402 ở notebook lịch sử và các lỗi cũ ngoài task; không sửa các snapshot đó.

Thời gian heldout trong trainer chịu ảnh hưởng cache feature và môi trường riêng của kiến trúc; dùng để chẩn đoán, không thay cho đo latency trên pipeline audio đầy đủ. WER/CER và checkpoint selection không dùng nhãn ở ngoài heldout đã khóa.

Các job chạy nền, không có lịch theo dõi mới. Chưa có kết quả fine-tune, WER cuối hoặc submission của ba model này tại thời điểm khởi chạy. Trạng thái thực tế cần đọc lại trên Kaggle khi người dùng nhờ kiểm tra.

Lần xác nhận sau sửa: cả ba notebook **v2 RUNNING**. Gipformer v2 đã qua preflight, đang giữ package dataset version3; hai Whisper v2 dùng dataset version4 với xử lý AMP đã sửa. Không suy RUNNING thành training_completed hoặc dùng loss khác kiến trúc để chọn model thắng.

## Cập nhật 22:08 VN — kết quả v2 và sửa nhãn Gipformer

Cả ba v2 đã COMPLETE và summary xác nhận792/792, export tồn tại. Kết quả đầy đủ ở [báo cáo kết quả](ASR_COMPARISON_RESULTS_2026-11-04.md). Hai Whisper cải thiện WER; Gipformer v2 bị loại vì decoding collapse, không dùng export này cho submission.

Nguyên nhân đã kiểm bằng tokenizer thật trên toàn bộ3.516 nhãn: vocabulary Gipformer dùng chữ hoa; nhãn chữ thường làm49.866/99.732 token thành unknown (50%). Sau sửa chữ hoa, train còn411/53.552 unknown (0,7675%), heldout37/5.894 (0,6278%); chỉ gồm chữ số và dấu cộng mà vocabulary không biểu diễn được. Không xóa mẫu hoặc tự diễn giải số.

Bản sửa dùng chung hàm chuẩn hóa chữ hoa cho audit và loss, chặn unknown chữ cái/tỷ lệ>1% trước train. Probe export phải có transcript không rỗng sau chuẩn hóa; dừng nếu≥95% heldout rỗng để tránh phí epoch tiếp theo. Chạy lại riêng Gipformer từ model gốc, không resume trọng số v2 bị hỏng; giữ split, seed, hai epoch và hyperparameter. Hai Whisper v2 được giữ nguyên.
