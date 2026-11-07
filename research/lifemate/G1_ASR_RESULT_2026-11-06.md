# G1 — Gipformer nhanh hơn nhưng giảm điểm hành động

Ngày kiểm tra: **06/11/2026, giờ Việt Nam**. [Notebook G1](https://www.kaggle.com/code/thanhthanh0217/notebook-zaic26-asr-pair-g1), **version 2 COMPLETE**. Lần inference cuối kết thúc lúc 00:01:59 VN ngày 06/11. Không tạo job mới, không sửa BEST hoặc nộp portal.

**Quyết định: không giữ phép thay trực tiếp ASR2 bằng Gipformer v3 trong Main200/E5.** Chênh lệch **-8.0817 điểm**, khoảng tin cậy 95% theo nguồn **[-13.8466; -2.2260]**. Đây là điểm proxy nội bộ trên dev-A gồm 152 nguồn, không phải điểm BTC và không phải so sánh với BEST MMR.

## Kết quả ghép cặp trên toàn bộ 152 nguồn

| Chỉ số | ASR2 | Gipformer v3 |
|---|---:|---:|
| Điểm với timeout đã ghi | 27.404971 | 19.323308 |
| Khớp final state | 63/152 (41.45%) | 52/152 (34.21%) |
| Mean call F1 bỏ qua state | 43.8518% | 39.0387% |
| Không gọi tool dù gold yêu cầu | 8 | 10 |
| Gold-empty đạt đủ điểm | 6/11 | 6/11 |
| Gọi tool thừa trên gold-empty | 5 | 5 |
| Timeout / execution error | 2 / 0 | 0 / 0 |
| Hash replay sai / state chưa biết / call đang dở chưa biết | 0 / 0 / 0 | 0 / 0 / 0 |
| P50 / P95 / max (giây) | 14.764 / 27.730 / 30.263 | 12.652 / 22.598 / 28.399 |
| Số lần nạp worker / tổng thời gian nạp (giây) | 3 / 86.258 | 1 / 31.452 |
| Tham số LLM+ASR | 5.321.691.648 | 4.608.917.047 |

10 nguồn tăng, 26 nguồn giảm, 116 nguồn bằng điểm. State chuyển từ sai sang đúng ở 11 nguồn và từ đúng sang sai ở 22 nguồn. Trong 26 nguồn giảm điểm, 20 mất state-match và 23 giảm call-F1; các nhóm này chồng lấp, không cộng chúng.

ASR2 có peak allocator 10,829 GiB trong tiến trình chứa cả LLM/ASR; Gipformer có LLM-process peak 9,369 GiB và ASR-process peak 0,417 GiB. Đây không phải tổng VRAM, không được cộng để kết luận A30. Hai preflight 4 mẫu đều có 0 timeout / 0 error; native ABI đã PASS trước các model stage.

## Đánh giá theo nhóm đã đăng ký

| Nhóm | n | ASR2 | Gipformer | Δ điểm | CI95 nguồn |
|---|---:|---:|---:|---:|---|
| Hành động, không ask | 120 | 26.94 | 17.85 | -9.09 | [-15.85; -2.62] |
| Chỉ ask | 7 | 0.00 | 0.00 | +0.00 | [0.00; 0.00] |
| Ask và hành động | 14 | 23.81 | 13.95 | -9.86 | [-28.57; 9.18] |
| Tối đa 1 gold call | 45 | 50.37 | 45.19 | -5.19 | [-18.52; 8.15] |
| Có chữ số trong request/arguments | 117 | 23.07 | 15.99 | -7.08 | [-13.33; -1.05] |
| Gold không gọi tool | 11 | 54.55 | 54.55 | +0.00 | [-27.27; 27.27] |
| Có tool hiếm | 28 | 17.14 | 6.43 | -10.71 | [-23.93; 0.00] |
| Có history | 110 | 26.48 | 16.90 | -9.59 | [-16.66; -3.03] |
| Nhiều gold call | 107 | 17.75 | 8.45 | -9.30 | [-15.57; -3.52] |
| Không có chữ số request/arguments | 35 | 41.90 | 30.48 | -11.43 | [-24.76; 1.90] |
| Không history | 42 | 29.81 | 25.68 | -4.13 | [-14.71; 5.92] |
| Không tool hiếm | 124 | 29.72 | 22.24 | -7.49 | [-13.76; -1.06] |
| Không proxy thời gian/ngày | 63 | 44.92 | 28.52 | -16.40 | [-25.93; -7.62] |
| Có proxy thời gian/ngày | 89 | 15.01 | 12.81 | -2.19 | [-9.21; 4.74] |

Các nhóm chồng lấp; CI chỉ mô tả, không hiệu chỉnh cho nhiều so sánh. Nhóm nhỏ còn bất định. Tool hiếm là tool xuất hiện tối đa 5 lần trong gold target của 1.081 nguồn train gốc. Nhóm chữ số kiểm chữ số thập phân trong request gold hoặc JSON arguments. Proxy thời gian kiểm từ khóa tiếng Việt, cú pháp ngày/giờ bằng chữ số hoặc tên argument chứa time/date/duration/hour/minute/day; đây không phải nhãn ngữ nghĩa đã kiểm chứng.

Bootstrap ghép cặp 5.000 lần, seed 2026, giữ đủ 152 nguồn kể cả 2 timeout. Phân tích độ nhạy theo tập installed-app + thứ tự gold tool cho CI 95% **[-13.9611; -2.3558]**, nhưng cả 152 signature đều chỉ chứa một nguồn: thực chất vẫn là bootstrap nguồn, **không phải bằng chứng độc lập** hoặc kiểm tra speaker/session. Chênh lệch nhỏ giữa hai CI do thứ tự lấy mẫu Monte Carlo.

Gate không đạt vì CI không dương, state-match và call-F1 giảm, false-empty tăng và nhiều subgroup giảm. Chỉ tốc độ/timeout cải thiện không đủ giữ candidate. Không mở protected confirmation hoặc tự đổi BEST.

## WER tốt hơn không đồng nghĩa pipeline tốt hơn

Phân tích bổ sung từ transcript đã có, không chạy ASR mới: 529 đoạn chung của 150 nguồn, 7.546 từ tham chiếu. Hai trace ASR2 timeout thiếu transcript nên không vào WER này, nhưng vẫn ở điểm agent trên 152 nguồn.

| WER mô tả | ASR2 | Gipformer |
|---|---:|---:|
| Tất cả 529 đoạn chung | 21,0973% | 13,0400% |
| Request cuối: 150 đoạn | 20,1038% | 12,9795% |
| History: 379 đoạn | 21,9417% | 13,0914% |
| 53 đoạn gold chứa chữ số | 23,7433% | 23,5294% |

Chuẩn hóa WER: NFC, lowercase, Unicode punctuation→space, gộp khoảng trắng; không chuyển số thành chữ. Đây là phân tích hậu nghiệm trên dev-A, khác bộ 350 audio dùng chọn epoch. WER trên nhóm chữ số không đo đúng/sai slot số.

Gipformer xuất 534/534 đoạn viết hoa và 0 đoạn có chữ số; ASR2 có 0 đoạn hoàn toàn viết hoa, 41/529 đoạn chứa chữ số. **Đây là khác biệt quan sát được, chưa chứng minh nguyên nhân giảm điểm.** Các lỗi ở thông tin quyết định hành động có thể quan trọng hơn tổng số từ sai.

Ở 150 nguồn có đầy đủ trace cả hai nhánh, danh sách và thứ tự few-shot lượt đầu **giống nhau 150/150**. Vì vậy chưa có bằng chứng quy mức giảm cho việc đổi lựa chọn demo ban đầu. Chưa tách ảnh hưởng của casing, cách biểu diễn số, lỗi nội dung quan trọng hoặc các lượt suy luận tiếp theo.

Đính chính diễn giải: câu tổng quát trong `diagnostics.json` rằng đổi ASR làm thay đổi cả text và dynamic E5 retrieval không phải một kết quả quan sát về demo selection. Bằng chứng đo được là demo lượt đầu không đổi như trên; ảnh hưởng qua các lượt sau chưa được tách riêng. Giữ nguyên artifact chẩn đoán cũ để bảo toàn lịch sử.

Bước nghiên cứu có cơ sở tiếp theo là đo riêng cách chuẩn hóa transcript/độ tương thích với LLM, hoặc recipe LLM học transcript của ASR mới, trước khi quyết định giữ model. Mỗi yếu tố phải là một ablation có control; không sửa nhiều yếu tố cùng lúc hoặc bảo đảm điểm sẽ tăng. Không chọn quy tắc theo từng lỗi dev-A rồi coi kết quả trên chính dev-A là xác nhận độc lập. Chưa mở job này.

## Kiểm chứng và khả năng tái tạo

Theo [kế hoạch G1](G1_ASR_EVALUATION_PLAN_2026-11-05.md), giữ nguyên Main200/E5, 152 ID, model exports, runtime, input order và watchdog 30 giây. Xác minh 37 artifact từ đúng v2, 4 stage theo thứ tự, SHA package/source/runtime/catalog/bundle, actual parameter counts, native manifest/weight và E5 trace pin. Dùng scorer đóng băng trong package; replay riêng trên Windows và WSL cho cùng từng mẫu (sai khác tổng floating-point < 1e-12). Ba test CPU với ví dụ bootstrap giải tích PASS. Không nạp model tại laptop.

- Bundle SHA: `09ec9d052eff7d9358811500180aa4f9365ed70d46210e0efdcd6f34924e0d61`.
- Ordered152ID SHA: `0ae3196e44b5b933ec24f8228ecdcd0f227947bda2d9ea615906a308c97a387c`.
- Scorer SHA: `908c63ca2cac6dff52d0e14de94ceb304ff983312ce5b558c1d2eae930c1e9b1`.
- ASR2 predictions SHA: `fecf45b230799f6a8b5f47cedd4e703738fb43bd73686f75c50b4a02eaad45d3`.
- Gipformer predictions SHA: `4126b530e33037a72b504e990a16997f30fb6abfef28d12ed598186d01d1cf6c`.
- ASR2/Candidate package SHA: `eb3eb968ed06065c814af054cf2c1b30a7f9016948c5667aae9ac0687dac1411` / `4bb716d6b5bbcac566db27288b659b117d3e1ec7de231e5a794220c07915b706`.
- Private aggregate report SHA: `4514883e98faed33d204e868ad71ea8291e8f48b5c004ce288552006f2512c4f`.
- Private scorer helper SHA: `6e584e16129dbf4b022e2fdeee9e32a53fab9ca9d5b2388a3c66083a171c4ae6`.

Artifacts nhỏ, script CPU `score_g1_v2.py`, `crosscheck_g1_scores.py`, `diagnose_g1_v2.py`, metrics chi tiết và 26 regression được lưu trong thư mục vận hành G1 của session. Lệnh tái tạo dùng script scorer trong thư mục vận hành với frozen package/data/results đã ghim; report cũ được bảo vệ khỏi ghi đè. Không commit data, audio, prediction, weights hoặc key. Việc dev-A đã được dùng nhiều lần giới hạn kết luận tổng quát; phép thay này bị loại cho cấu hình đã đo, không chứng minh Gipformer kém hơn trong mọi recipe.
