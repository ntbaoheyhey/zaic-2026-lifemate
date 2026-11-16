# D2 — Thang oracle và phần điểm còn mất

Hoàn tất: đủ tám bậc và phép đo audio/gold cùng nền cho cả BEST và main. Tập dev-A152, cùng proxy scorer D1. Bằng chứng trong `D-FINDINGS.jsonl` (D-002/004/012/017/018/024–027); không dùng prediction public. Các oracle dùng nhãn chỉ ở chẩn đoán local.

| Bậc | Cấu hình | Điểm | Giới hạn diễn giải |
|---|---|---:|---|
| 1 | BEST, audio, T4×2 FP16 | 22,730263 | Baseline triển khai đã có |
| 2 | BEST, gold, Mac MLX4bit | 32,250418 | Control Mac audio riêng là17,881161; không lấy32,25−22,73 làm ASR gap |
| 3 | Main FT E5, audio V2, T4×2 FP16 | 27,404971 | So BEST cùng T4:+4,674708, CI95[−0,274671;10,176261] |
| 4 | Main FT E5, gold, Mac MLX4bit | 31,469298 | So BEST cùng Mac:−0,781119, CI95[−7,525102;5,552462] |
| 5 | Main gold + chỉ biết tập tên tool đúng | 50,540414 | Chỉ đưa tập tên và lọc schema tương ứng, không số lần/thứ tự/argument; model tự quyết định chuỗi |
| 6 | Main gold + tên/thứ tự/số call đúng | 47,872807 | LLM tự điền argument; chỉ104/152 thực thi đủ chuỗi;8timeout60s; biết số call cũng cung cấp điểm dừng |
| 7 | Thay argument bằng gold trên call cùng tên/occurrence | BEST54,734469; main48,775063 | Giữ tên/thứ tự/số call gốc; không phải sửa bậc6 rồi cộng tiếp |
| 8 | Chọn prefix có điểm tốt nhất của trajectory gốc | BEST41,419363; main37,603383 | Chỉ xóa suffix; không sinh call thiếu hay cứu dừng sớm |

**Phần audio đã tách cùng nền:** BEST Mac audio17,881161→gold32,250418, tăng14,369256đ, CI95[8,116019;20,703582], nguồn `outputs/v10-d/asr-pair.json`. Main Mac audio23,863304→gold31,469298, tăng7,605994đ, CI95[1,469207;13,618421],25thắng/10thua/117hòa; nguồn `outputs/v10-d/main-mac-audio-gold-paired-01.json` (D-027). Can thiệp thay toàn bộ transcript yêu cầu/history và bỏ chi phí ASR khỏi deadline60s; đây là ảnh hưởng tổng của đường audio, chưa phải CER→điểm thuần. Main audio chạy4chunk38, reset cache/load giữa chunk; không dùng để suy latency hoặc tương tác ASR×FT. Không suy A30 từ Mac hay T4.

Main audio/gold khớp19hash code và LLM manifest;534transcriptASR khớpcontrolBEST. Cả hai0timeout/execution/schema/hasherror; state đúng61→71/152, false-empty8→7, true-empty đúng7→6/11. Các thay đổi bù trừ nhau, không được suy rằng transcript gold cứu mọi mẫu. Tái tạo audit: `.venv-full/bin/python outputs/v10-d/summarize_main_audio_pair.local.py --output outputs/v10-d/main-mac-audio-gold-paired-RECHECK.json`.

**Thác nước phải có nhánh.** Từ BESTgold32,250418, sửa argument giữ cấu trúc lên54,734469 (+22,484051); chọn điểm dừng prefix giữ các call còn lại lên41,419363 (+9,168945). Từ maingold31,469298, hai nhánh tương ứng là48,775063 (+17,305764) và37,603383 (+6,134085). Các nhánh sửa trên cùng control ban đầu, có thể cùng cứu một mẫu; cộng delta sẽ tính trùng. Bậc6 đã biết số call nên không thể coi một oracle dừng tiếp theo là yếu tố độc lập. Bậc5–6 cũng so riêng với bậc4: names lọc schema còn sequence giữ catalog đầy đủ, nên chênh lệch giữa chúng không tách riêng tác dụng thứ tự.

**Đổi tên hậu kỳ không đủ.** Sửa tên theo vị trí mà giữ argument/count chỉ cho BEST31,574770 (−0,675647) và main32,869152 (+1,399854). Đây là replay CPU, khác phép sinh lại argument ở bậc5–6. Nhóm wrong-tool main42/152 có trần thay cả trajectory+26,809211đ, nhưng chỉ sửa tên thu lại+2,730263đ; nhãn wrong-tool thường che thiếu đọc, hỏi hoặc dữ kiện.

**Empty và timeout:** BESTgold15false-empty/152, mainGold7/152; cả hai0timeout60s. Nếu thay toàn trajectory của các false-empty bằng gold, giới hạn lạc quan lần lượt+9,868421 và+4,605263đ. Không được ép mọi mẫu thành có call: dev-A có11gold-empty. Mainaudio T4 có3timeout30s và8false-empty; chưa đo oracle bỏ timeout T4, nên không gán3mẫu thành+1,973684đ thực thu. Main audio Mac có8false-empty,0timeout60s. D5 reminder đã cho delta0 dù false-empty7→6; chưa chứng minh nguyên nhân nằm ở training/EOS.

Tái tạo các replay: `.venv-full/bin/python scripts/diagnose_v10.py arm --root "$LIFEMATE_DATA_ROOT" --predictions outputs/v10-d/main-gold152-01.jsonl --output outputs/v10-d/main-gold-RECHECK.json`. Tái tạo bậc5/6: `scripts/diagnostic_oracles_v10.py --mode names` hoặc `--mode sequence`, cùng main MLX4bit/bank/budget, có khóa Mac; bốn chunk38 mẫu để mỗi bước≤45phút, hợp nhất đúng152ID trước chấm. Chi tiết oracle được ghi ở `oracle_interventions`; không upload bất kỳ nhãn nào.

Oracle tên đồng thời làm schema ngắn hơn, nên đây là can thiệp cung cấp tập tool đúng, không phải phép tách riêng hiệu ứng kiến thức khỏi độ dài prompt. Bậc6 ép tên của proposal nhưng không tạo argument khi model không đề xuất được; báo tỷ lệ thực thi đủ chuỗi để không gọi một oracle bị controller chặn là hoàn hảo.

**Oracle chuỗi đủ152 (D-025):** main gold31,469298→47,872807, +16,403509đ, CI95[9,203125;23,435764],42thắng/11thua/99hòa.104/152 thực thi đủ chuỗi tên, còn9false-empty;8timeout,36maxsteps và146lượt oracle không nhận được proposal. Không có lỗi thực thi, schema hoặc hash trong call đã thực thi. Có tên và số call đúng vẫn không bảo đảm model đề xuất argument trong budget; các kiểm schema/reference/chặn lặp của controller vẫn giữ nguyên. Vì vậy47,87 là kết quả của can thiệp cụ thể, **không phải trần khi chuỗi được thực thi hoàn hảo**. Nguồn `outputs/v10-d/main-oracle-sequence-paired-03.json`; tái tạo bằng `outputs/v10-d/summarize_oracle_pair.local.py sequence --output outputs/v10-d/main-oracle-sequence-paired-RECHECK.json`.

**Audit dừng rỗng của oracle chuỗi (D-026):** cả146 proposal bị từ chối đều là chuỗi rỗng, `No argument proposal`, trên57 mẫu;15 mẫu có hiện tượng này trước call đầu. Đây không phải146 call sai cú pháp. Mọi chuỗi tên đã thực thi đều là prefix đúng của gold;48 chuỗi thiếu gồm36maxsteps,4generation-budget-stop và8timeout. Oracle đưa các lượt không có proposal về nhánh sửa định dạng của controller. Chưa can thiệp EOS hoặc training nên không quy nguyên nhân cho chúng. Nguồn `outputs/v10-d/sequence-stop-audit-01.json`; lệnh `outputs/v10-d/audit_sequence_stops.local.py` với tên output mới.

**Oracle tập tên đã đủ 152 (D-024):** main gold31,469298→50,540414, +19,071115đ, CI95[13,155127;25,172332], 41 thắng/4 thua/107 hòa; không timeout, lỗi schema hoặc hash. 83/152 chuỗi tên thực thi đúng hoàn toàn, còn10 false-empty. Trong gain, +3,289474đ đến từ biết đúng11 gold-empty, +15,781642đ từ141 mẫu cần hành động. Có102 lượt model bị oracle từ chối proposal; controller tiếp tục sửa theo luật cũ. Thêm oracle argument vào trajectory mới này đạt70,505430: đây là phép sửa kết hợp có nhãn, khác oracle argument trên control48,775063. Không cộng hai delta.
