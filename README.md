# Zalo AI Challenge 2026 — LifeMate

Repository private của nhóm 3 người, dùng để phát triển giải pháp và trao đổi công việc. Cập nhật ban đầu: 01/11/2026.

**Hướng giải:** ASR tiếng Việt → LLM hiểu context/history → thực thi tool qua runtime BTC → xuất tool calls và state hash.

## Bắt đầu ở đây

- [Discussions — trao đổi chung, câu hỏi, quyết định kỹ thuật](https://github.com/ntbaoheyhey/zaic-2026-lifemate/discussions).
- [Issues — nhận việc, báo lỗi, theo dõi thí nghiệm](https://github.com/ntbaoheyhey/zaic-2026-lifemate/issues).
- [Cài đặt local và kiểm tra dữ liệu](docs/setup.md).
- **[Chạy baseline đầu tiên](docs/first-baseline.md)** và [chia việc cho ba thành viên](docs/team-first-week.md).
- **[Chạy pipeline audio → agent → kết quả](docs/audio-pipeline.md)**, gồm ASR history và đo thời gian toàn mẫu.
- [Kết quả đầy đủ 50 dev, gồm ASR và giới hạn](docs/audio-benchmark-2026-11-01.md).
- [Đối chứng controller: giữ bản audio cũ, các bản batch là thử nghiệm](docs/controller-benchmark-2026-11-01.md).
- [Cách nhóm phối hợp](CONTRIBUTING.md) và [roadmap](docs/roadmap.md).
- [Báo cáo nghiên cứu LifeMate](research/LIFEMATE_RESEARCH_2026-11-01.md).

## Trạng thái hiện tại

- Bộ kit đã kiểm tra: v3.2.0; 1.545 mẫu train, 634 mẫu public test.
- Khoảng 66% mẫu có history; catalog public có 11 app chưa có trong catalog train.
- Đã replay 3.541 gold tool call của train: không có sai khác kết quả/state với nhãn.
- Có CLI tạo split, agent từ transcript, backend MLX/Transformers, proxy evaluator và trace lỗi.
- Đã chạy đủ 50 dev trên Mac và đối chứng trên 25 dev bổ sung. Giữ `--controller baseline` làm mặc định (6,67/100 proxy audio). V3 tăng proxy gold 12,00 → 16,67 trên tập 50 nhưng audio chỉ đạt 6,00; v4 audio đạt 2,00. Hai bản batch cần chọn rõ khi thử nghiệm. Xem [báo cáo controller](docs/controller-benchmark-2026-11-01.md).
- Split mặc định: 1.081 train / 232 dev / 232 validation. Lượt smoke dùng dev, không dùng validation để chọn prompt.
- Có ASR tích hợp và chấm WER/CER trên train; chưa fine-tune. Proxy evaluator chưa thay thế scorer BTC. Replay gold là kiểm tra dữ liệu, không phải điểm của mô hình.

Các kết quả chi tiết được tạo local bằng script trong `research/lifemate/`, không cần đưa dữ liệu thi lên GitHub.

## Ràng buộc thiết kế

| Hạng mục | Giới hạn LifeMate |
|---|---|
| Tổng model | Dưới 6B tham số |
| Riêng LLM | Dưới 5B |
| Context | Tối đa 16.384 token |
| Inference | Offline, tối đa 30 giây/mẫu |
| Máy chấm | 1 NVIDIA A30, CPU 16 core, RAM 64 GB |
| Môi trường | Một ToolEnv/mẫu; nộp mọi call; không đọc trực tiếp file state |

Luật có thể cập nhật; luôn đối chiếu [portal chính thức](https://challenge.zalo.ai/portal/lifemate) và Docker guideline BTC.

## Các mốc chính — giờ Việt Nam

- **16/11/2026 23:59:** nộp và đóng băng giải pháp.
- **20/11/2026 09:00:** nhận private test.
- **23/11/2026 23:59:** nộp kết quả private bằng giải pháp đã đóng băng.

## Dữ liệu và tài nguyên

Mỗi thành viên đặt bộ kit ngoài Git và khai báo `LIFEMATE_DATA_ROOT` trên máy mình. `.gitignore` loại dữ liệu thi, audio, runtime BTC, model weights, prediction và secrets. Không dùng `git add -f` để đưa các file này vào repo; không dán dữ liệu cá nhân hoặc raw state vào Issues/Discussions.

Tài nguyên phát triển dự kiến: Mac M3 Pro 36 GB và Kaggle Free của các thành viên. Không áp dụng ngân sách/metric của DataMate cho LifeMate.
