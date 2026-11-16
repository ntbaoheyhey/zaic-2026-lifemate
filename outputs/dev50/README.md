# 50 mẫu dev cố định

Lấy 50 ID đầu từ partitions.dev trong outputs/splits.json, seed 2026.

Đây là subset nội bộ từ train của BTC, không phải tập dev chính thức hoặc validation.

File dev50.jsonl chứa input, transcript gold và label train để phân tích local. Agent chỉ nhận các trường được whitelist bởi lifemate.data.make_input; không đưa nguyên label vào prompt.

Đường dẫn audio vẫn tương đối với thư mục train/ trong bộ kit gốc. Không chuyển thư mục này thành dataset root của CLI.

Để runner chọn đúng 50 mẫu: lifemate infer --manifest outputs/splits.json --partition dev --limit 50 (kèm --root, --model và --output như hướng dẫn baseline).

Dữ liệu thi và file này giữ local, không commit hoặc upload công khai.
