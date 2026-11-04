# D3 — Phân loại lỗi và phản chứng

Trạng thái: đã đo BEST gold152, fast FT heldout150; main gold đã đủ152. Nhãn chi tiết có cả request, predicted/gold calls nằm trong `research/lifemate/d3-labels.jsonl`, **chỉ local, không commit/upload**. Nguồn D-004–D-019 trong `D-FINDINGS.jsonl`; chưa dùng prediction public.

## Nhãn chính, không phải nguyên nhân duy nhất

`scripts/diagnose_v10.py:classify` ưu tiên: đúng → false-empty → gold rỗng nhưng có call → env/hash lỗi → thừa tên/call → thiếu read → sai tên → sai argument → thiếu ask/ý định chưa hoàn tất → thứ tự/state. Một mẫu có thể mắc nhiều lỗi; thứ tự này buộc chọn một nhãn có thể tái tạo. `wrong_tool` bao gồm các trường hợp thiếu read hoặc đáng lẽ phải hỏi. Subtype `normalization` là phần dư chưa tách, không được diễn giải thành toàn bộ lỗi chỉ cần ép kiểu.

| Nhóm theo luật gốc | BEST gold /152 | Main gold /152 | Fast FT heldout /150 |
|---|---:|---:|---:|
| Sai tên tool | 33 (21,71%) | 42 (27,63%) | 32 (21,33%) |
| Sai argument | 33 (21,71%) | 32 (21,05%) | 24 (16,00%) |
| Thừa call | 29 (19,08%) | 18 (11,84%) | 5 (3,33%) |
| Empty sai | 15 (9,87%) | 7 (4,61%) | 44 (29,33%) |
| Thiếu call đọc | 6 (3,95%) | 5 (3,29%) | 5 (3,33%) |
| Ý định/chưa hoàn tất | 2 (1,32%) | 10 (6,58%) | 16 (10,67%) |
| Cần hỏi lại | 1 (0,66%) | 1 (0,66%) | 4 (2,67%) |
| Đúng hoàn toàn | 33 (21,71%) | 37 (24,34%) | 20 (13,33%) |

**Kiểm tay30:** chọn ngẫu nhiên seed2026 trong119 lỗi BESTgold, D đọc request và cả hai chuỗi call; đồng ý25/30=83,33%, Wilson95[66,44;92,66]%. Một người kiểm, chưa có đánh giá độc lập hoặc mẫu đại diện riêng cho main/heldout. Năm điều chỉnh: `train_1339`, `train_0311` sai-tool→thiếu-read; `train_1605`, `train_1687` sai-tool→cần-hỏi; `train_1664` thừa-call→sai-argument. JSON nhãn giữ cả `rule_category` và kết quả kiểm tay; bảng trên giữ luật gốc để phản chứng có denominator cố định. Chi tiết: `outputs/v10-d/manual30-review.json`.

## Ba nhóm lớn nhất: sửa riêng từng nhóm

Mỗi intervention replay một ToolEnv mới cho mỗi mẫu; không đưa oracle vào inference. Mẫu ngoài nhóm giữ nguyên prediction. Các mức tăng sau là trên **toàn152**, không phải chỉ nhóm con.

| Nhóm | Can thiệp chỉ một yếu tố | Mức tăng điểm | CI95 | Trần thay toàn trajectory bằng gold |
|---|---|---:|---|---:|
| Argument,33mẫu | Thay argument bằng gold cùng tên/occurrence; giữ thứ tự/số/tên call | +13,223684 | [8,791667;18,182018] | +17,171053 |
| Tool,33mẫu | Thay tên theo vị trí; giữ argument và số call | +2,127193 | [0,657895;3,771930] | +20,833333 |
| Extra,29mẫu | Chỉ bỏ surplus tên/occurrence; chọn tập bỏ có điểm tốt nhất bằng oracle | +9,035610 | [5,532190;12,977626] | +14,770259 |

Đổi tên đơn giản không cứu được phần lớn nhóm “sai tool”: thiếu read, dữ kiện hoặc ask vẫn còn. Oracle argument trên **mọi mẫu** cho +22,484051, lớn hơn can thiệp chỉ nhóm argument vì nhãn độc quyền che lỗi đi kèm. Không cộng các delta độc lập. “Trần thay cả trajectory” là bound lạc quan về số điểm của một nhóm, không chứng minh một module sẽ sửa được nhóm đó.

Nguồn `outputs/v10-d/best-gold-groups-02.json`. Tái tạo: `.venv-full/bin/python scripts/diagnostic_groups_v10.py --root "$LIFEMATE_DATA_ROOT" --diagnosis outputs/v10-d/best-gold-diagnosis.json --output outputs/v10-d/groups-recheck.json`. Artifact `best-gold-groups.json` ban đầu có trường state-fixed chưa điền; không dùng trường đó, bản02 sửa thống kê state và giữ nguyên delta/CI.

## Main gold: ba nhóm lớn nhất cũng có phản chứng

Main có115/152 mẫu chưa đạt điểm1; giảm empty không đủ làm tăng tổng điểm. Nhãn chi tiết364 lỗi đã gồm BESTgold119, mainGold115 và fastHeldout130. Bảng main dùng cùng luật tự động; độ chính xác kiểm tay83,33% chỉ áp dụng mẫu BEST đã kiểm.

| Nhóm | Số mẫu | Can thiệp riêng nhóm: tăng điểm | CI95 | Trần thay cả trajectory bằng gold |
|---|---:|---:|---|---:|
| Sai tên tool | 42 | +2.730263 | [0.876645; 4.923246] | +26.809211 |
| Sai argument | 32 | +11.162281 | [6.622259; 16.274671] | +18.399123 |
| Thừa call | 18 | +5.778509 | [2.704404; 9.101334] | +9.067982 |

Nguồn D-018, `outputs/v10-d/main-gold-groups.json`; cùng định nghĩa can thiệp và bootstrap1000 seed2026 như BEST. Sai-tool gồm nhiều lỗi cấu trúc, nên đổi tên theo vị trí chỉ thu lại2,73đ so với26,81đ nếu thay cả quỹ đạo. Không coi26,81đ là hiệu quả có thể đạt chỉ bằng chọn tool.

## Empty: điều gì đã chứng minh

- Heldout E5 có46zero/44false-empty thuộc **fast FT**, không phải main. Main audio V2 chỉ14zero/8false-empty. Hai tập/checkpoint khác nhau, không gộp tỷ lệ.
- BESTgold14/15false-empty dừng `final_text`,1hết bước; main audio8/8 và fast heldout44/44 đều `final_text`, không timeout. Mọi generation liên quan có finish=`stop`, không `length`. Ví dụ có model chỉ xác nhận đã thực hiện, có model trả lời từ history, có model hỏi bằng văn bản. Native controller chấp nhận văn bản không-call làm điểm dừng.
- Audit chi tiết D-019: mainGold7/7, mainAudio8/8 và fastHeldout44/44 false-empty có decoded output rỗng hoàn toàn; mainGold dừng sau1token. Với các FT này, “final_text” là tên nhánh controller, không có nghĩa model đã trả một câu văn. Bằng chứng `empty-token-audit-01.json`; không suy rằng chuỗi trắng là argument hay tool-call bị parse mất.
- Template base/main có cùng SHA256 `a4aee8af…28f715`, EOS đều `<|im_end|>`. Không thấy khác template/EOS giữa hai checkpoint. Không đủ để bác bỏ mọi ảnh hưởng của template; muốn kết luận causal phải đổi một yếu tố trong ablation.
- Dataset FT main/fast giống nhau:2.450completion từ803nguồntrain;852terminal chỉ EOS. 142/924 ví dụ bước0 không-call, gồm71gold+71ASR, nhưng **0 ví dụ bước0 dừng rỗng khi gold cần call**. Heldout150 không giao train FT. Vì vậy giả thuyết “gán nhầm nhãn dừng cho request cần tool” bị bác bỏ trong artifact này. Loss trung bình từng completion khiến terminal có trọng số theo số ví dụ; ảnh hưởng tới empty vẫn là giả thuyết chưa ablate training.

Nguồn `training-terminal-audit-02.json`, `eos-template-audit.json`, `*-groups*.json` trong `outputs/v10-d/`. Tái tạo audit train: `.venv-full/bin/python scripts/diagnostic_training_v10.py --root "$LIFEMATE_DATA_ROOT" --output outputs/v10-d/training-recheck.json`. D5 sẽ thử lời nhắc tại đúng nhánh initial-empty, giữ template/EOS/model; không coi giảm zero-call tự nó là tăng điểm.

**Phản chứng prompt H2 đã xong (D-023):** cùng model/template/EOS và core, thêm reminder ở initial-empty không tăng điểm:31,469298 giữ nguyên,CI95[0;0]. False-empty7→6 nhưng mẫu được gọi tool mới có argument sai. Vì vậy reminder này không giải thích hoặc chữa được phần điểm mất; nguồn training của stopping vẫn chưa được chứng minh nhân quả.
