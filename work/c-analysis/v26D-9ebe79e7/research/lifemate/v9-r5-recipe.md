# R5 — recipe CPU đã chuẩn bị, chưa train

Run `v9-r5-recipe-cpu-02` dùng transcript ASR thật đã cache và target/replay G3 đã kiểm. Không chạy model, không đổi bộ lọc slot, không đọc nhãn dev để chọn. Chi tiết hash và số đo ở `v9-r5-recipe-cpu-02-summary.json`; dữ liệu chỉ nằm trong `outputs/v9-r5-recipe-cpu-02/`.

| Nhóm nguồn | Tổng | Không cần call | Tỷ lệ |
|---|---:|---:|---:|
| Train hợp lệ, trừ heldout-agent và heldout-loss | 911 | 72 | 7,9034% |
| Gold chọn cố định | 128 | 10 | 7,8125% |
| ASR có lỗi chọn cố định | 51 | 4 | 7,8431% |

Tỷ lệ tính theo yêu cầu gốc. Terminal sau một chuỗi call vẫn thuộc mẫu cần call. Bỏ toàn bộ nguồn/mode nếu thiếu một bước, thiếu terminal hoặc có bước vượt 8.072 token; không để lại terminal đơn độc. Trong ASR cũ có đủ chuỗi và có lỗi nhận dạng, có 47 nguồn cần call và 71 nguồn không cần call; recipe giữ 47 nguồn cần call và lấy 4 nguồn không cần call theo seed cố định. Không nhân ASR-mix4.

Mỗi cấu hình prompt có hai nhóm 438 cặp:

- Control: 331 cặp gold từ 128 nguồn, cộng 107 cặp gold lặp của đúng 51 nguồn được chọn cho ASR.
- ASR-errors: giữ nguyên 331 cặp gold, thay 107 cặp lặp bằng ASR thật của cùng nguồn. Target, thứ tự nguồn và số lần giám sát giống control.

Đã dựng cả E5 2.048 token và few-shot 0, kiểm 438 cặp mỗi cấu hình bằng renderer inference hiện tại, template không thinking và completion mask chính xác. Gold/ASR đều giữ đủ chuỗi và target từ actual calls của replay đã audit; không gọi lại ToolEnv. E5 tối đa 8.018 token, few-shot 0 tối đa 6.502. 665 unittest với dữ liệu BTC và Ruff 477 file đạt.

Recipe này chỉ tách tác động của thay gold bằng ASR có lỗi trong một tập đã cân bằng. Chưa đo riêng lợi ích của cân bằng tỷ lệ, chưa chứng minh đây là nguyên nhân gây empty, và chưa chứng minh chất lượng agent tăng. Tập con cũng chưa đại diện mọi độ dài hoặc ứng dụng. Transcript là cache ASR gốc đã audit, chưa phải dữ liệu tái chép bằng ASR2. Heldout-loss giữ nguyên hash; heldout-agent150 và mọi dev/public không vào tập train mới.

Bước tiếp theo phải nhận kết luận V2 của P; nếu P loại hai model LLM liên tiếp thì dừng nhánh. Nếu còn tiếp tục, dùng cấu hình prompt đã chốt, cùng base/seed/số optimizer-step cho cả hai nhóm và đánh giá trên train-heldout cố định. Mac phải có khóa riêng, không có job model khác, còn ít nhất 120 GiB; toàn bộ lượt thử tối đa một giờ, không mặc định chạy hết epoch.

Hai smoke MLX BF16/4-bit trước đây đều lỗi `metal::malloc Resource limit (499000) exceeded`. Cần kiểm backward ngắn và dự toán thời gian trước paired LoRA; kết quả CPU này không xác nhận runtime. Runner `train_lora.py` cũ còn gate/state v4 của P, nên không dùng mặc định để chạy R. Không train full hoặc push Kaggle trong lượt chuẩn bị này.
