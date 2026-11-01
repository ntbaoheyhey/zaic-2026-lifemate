# P1 — chẩn đoán trước E1, 02/11/2026

G0 đã qua: 152 dev-A / 80 dev-B tách cố định; gold replay cả hai tập 100/100;
cache parity trên10 mẫu trùng26/26 output sau khi căn snapshot theo chunk512;
control đủ152 mẫu, không prediction thiếu, không execution error.

## Đã đo

- Control gold dev-A: **16,2171/100 proxy**, state53/152, timeout12/152,
  P95=30,0255s. Timeout vẫn tính0 trong mẫu số.
- Do-nothing dev-A: **7,2368/100**, state36/152. State match đơn lẻ không chứng
  minh đã hoàn thành yêu cầu; các task chỉ đọc/hỏi có thể giữ state ban đầu.
- Nhóm has_write:111 mẫu, score16,6517, 15 mẫu điểm đầy đủ. Không phải mọi
  điểm của control đến từ mẫu rỗng, nhưng năng lực hành động còn thấp.
- Ask-only7 và ask-plus-action14 đều score0; meta recall0/21. Read recall28/143,
  write recall40/175. Taxonomy tự động là dấu hiệu, chưa phải nguyên nhân chắc chắn.
- Có7/512 lượt sinh bị cắt (1,3672%). Chưa đạt điều kiện >3% để thử E4 trên
  control; cần đo lại trên cấu hình thắng khi đến E4.
- Chỉ4 mẫu gold không rỗng có stop ở step0 với0 call. Tổng số stop=done không
  đồng nghĩa tất cả đều dừng sớm trước khi làm việc.
- Trong **partition train** (1081), 151/151 ask đều ở cuối gold call list.
  “Ask đi kèm call khác” không tự chứng minh cần tiếp tục sau ask. E2 vẫn cần
  kiểm chứng theo kế hoạch; không thay policy chỉ từ static review.

## Đã xác minh từ checkpoint local

Template Qwen3.5 dùng tools=, tool_calls có function.name/arguments và role=tool.
Wire format là tool_call/function=/parameter= pseudo-XML. Template cho phép
lời dẫn tự nhiên trước call, cấm hậu tố sau call. Parser E1 phải theo điều này,
không suy đoán rằng mọi response phải bắt đầu ngay bằng tag.

Role tool được template bọc bằng tool_response trong message tương ứng. Mẫu
tự tạo xác nhận x-ref, x-match và required còn trong prompt đã render.
Các marker tool call vẫn được giữ khi tokenizer local decode với skip_special_tokens.
Chưa có model inference E1; rendering thành công không phải bằng chứng tăng score.

Nguồn và checksums: p1-native-template-evidence.json. Render tự tạo giữ local:
outputs/p1-native-template-synthetic.txt. Không sử dụng transcript/nhãn dev để
tạo few-shot hay huấn luyện; chưa đọc lỗi riêng dev-B/validation.

## Quyết định kế tiếp

E1 thay giao thức tool-use theo template native, giữ Qwen3.5, greedy, 256 output
token, 16K context, 30s và cùng152 ID dev-A. Baseline CLI vẫn mặc định.
Implement và test --controller native trước; smoke10, native cache parity10,
rồi full dev-A gold và paired bootstrap1000 so với control G0.
Chưa fine-tune, chưa đổi model, chưa dùng thêm dev-B. Giới hạn hiện tại: dev-B1/6,
validation0/2. Làm trực tiếp trong chat chính, không helpers/subagents.
