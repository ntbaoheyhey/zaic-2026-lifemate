# ASR comparison — kết quả v2, kiểm 22:08 VN 04/11/2026

Đã đối chiếu trạng thái API, summary, provenance, preflight, history và manifest export của ba notebook v2. Tất cả hoàn tất792 bước/2epoch trên cùng3.166 audio train và350 audio heldout; reference có4.952 từ/15.910 ký tự theo chuẩn hóa đã khóa. Chỉ metadata và prediction heldout được tải về để kiểm, không tải weights về máy phát triển.

| Model | WER gốc | WER FT được chọn | CER gốc | CER FT | Epoch chọn | Thời gian trainer | Kết luận |
|---|---:|---:|---:|---:|---:|---:|---|
| PhoWhisper-medium v2 | 27,9483% | 18,6995% | 18,5795% | 12,9730% | 2 | 88,10 phút | Cải thiện; export có thể đưa sang smoke tích hợp |
| Whisper large-v3-turbo v2 | 35,7229% | 18,1139% | 24,9277% | 12,2187% | 2 | 82,09 phút | Cải thiện; export có thể đưa sang smoke tích hợp |
| Gipformer1.5 v2 | 17,4879% | 100,0000% | 12,0679% | 100,0000% | 1 | 65,45 phút | Loại bản FT: nhãn tokenization sai casing |

Nguồn output:

- [PhoWhisper-medium](https://www.kaggle.com/code/thanhthanh0217/notebook-zaic26-asr-phomedium-ft): notebook v2, output `asr-comparison/`.
- [Whisper turbo](https://www.kaggle.com/code/hoangan269/notebook-zaic26-asr-whisperturbo-ft): notebook v2, output `asr-comparison/`.
- [Gipformer](https://www.kaggle.com/code/gianghuongtruong/notebook-zaic26-asr-gipformer15-ft): kết quả trong bảng là notebook v2; version mới chạy sửa nhãn không được trộn với bảng này.

## Bằng chứng lỗi Gipformer

Baseline350/350 transcript khác nhau, không có transcript rỗng. Epoch1: cả350 đều chỉ là ký hiệu unknown U+2047; epoch2:350/350 transcript vẫn rỗng sau chuẩn hóa. Vì vậy WER/CER100% là lỗi model đầu ra thật, không chỉ lỗi hiển thị metric. `reload_probe` cũ chỉ kiểm chuỗi thô không rỗng nên ký hiệu unknown đã lọt qua.

Tokenizer SentencePiece thật có2.000 token, unknown ID2. Trainer v2 áp chữ thường, trong khi vocabulary dùng chữ hoa. Kiểm toàn bộ3.516 nhãn: unknown chiếm50% token khi dùng chữ thường; sau chữ hoa còn0,7536%, tất cả unknown còn lại là chữ số/dấu cộng. Bản sửa chỉ thay casing theo vocabulary, không bỏ dữ liệu hoặc đổi nội dung số, và audit train/heldout riêng trước train. Kết luận nguyên nhân dựa trên mapping tokenizer/nhãn và pattern prediction, không suy từ training loss.

## Cách dùng kết quả

Whisper turbo FT có WER thấp hơn PhoWhisper FT trên heldout này; chưa có bootstrap CI hoặc chấm action để kết luận tốt nhất toàn pipeline. Gipformer gốc17,49% vẫn là đối chứng đáng giữ; bản FT v2 không hợp lệ để dùng tiếp.

ASR2 hiện tại chưa được đo lại ở lượt kiểm này. Phải giữ nguyên LLM, prompt, few-shot, tools, precision, thứ tự mẫu và watchdog khi so pipeline/submission. Thời gian trong trainer có cache feature nên không dùng thay latency audio đầy đủ. Không đổi BEST hoặc nộp portal từ những số WER này.

## Bản sửa đang chạy

Gipformer notebook v3 dùng package dataset version5, bắt đầu lại từ checkpoint gốc đã ghim. Sửa casing và audit không đổi audio/split, nhãn gốc trong dataset hoặc hyperparameter. Số đếm native đã xác minh69.651.511, gồm1.026.000 tham số head CTC đóng băng; tổng bảo thủ với LLM4.729.516.599, vẫn dưới6 tỷ.

Audit nhãn sau sửa: train411/53.552 token unknown (0,7675%), heldout37/5.894 (0,6278%); không có chữ cái unknown. Các số/dấu cộng không được vocabulary biểu diễn vẫn giữ thành unknown, không bỏ mẫu hoặc tự đổi nội dung số. Chặn unknown chữ cái và tỷ lệ>1%; dừng nếu≥95% prediction heldout rỗng sau chuẩn hóa. Full unittest638 PASS có data BTC; Ruff các file thay đổi và format toàn repo PASS. Chưa có kết quả chất lượng v3 khi bắt đầu chạy; không thay số v2 trong bảng bằng suy đoán.
