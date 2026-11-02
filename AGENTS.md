# LifeMate — phát triển tự động theo v4

- Nguồn chỉ thị duy nhất là `research/lifemate/codex-mega-prompt-v4.md`.
- Đọc HANDOFF và state trước khi làm; sau nén context đọc thêm file này.
- Kiểm PID, command và start time của job thật trước khi khởi chạy job mới.
- Làm một mình, trực tiếp; không helper, subagent hoặc gọi Codex/AI khác.
- Không dùng các thư mục điều phối phiên cũ; giữ nguyên lịch sử của chúng.
- Làm trên `codex/lifemate-autopilot`, cập nhật draft PR #7 vào `main`.
- Không merge, force-push, rewrite history, chi tiền hoặc nộp bài trên portal.
- Không thêm model/dataset ngoài `configs/models.json`; kiểm release và licence.
- Không đưa label, final_state hoặc hidden environment vào input của agent.
- Một ToolEnv mỗi mẫu; giữ mọi actual call; không API ngoài khi inference.
- Training, few-shot và trajectories chỉ từ partition train gốc.
- Không sửa `outputs/splits.json`; metadata audit không phải model evaluation.
- Không hard-code tên app/tool/ID/argument/nội dung dev vào policy.
- LLM dưới 5B; tổng inference gồm ASR và adapter dưới 6B; kiểm tensor thật.
- Dev-B tối đa 6 lần, validation tối đa 2 ứng viên, mỗi ứng viên một lần audio.
- Giữ historical charges; reserve state và journal trước mọi held-out run.
- Validation khóa tới T10, sau khi ứng viên có số đo CUDA từ T9.
- Không chỉnh cấu hình sau khi xem validation; không chạy lại để chọn kết quả đẹp.
- C1 native là mặc định CLI; baseline vẫn chọn được bằng flag.
- V4 giữ khi delta và CI lower đều dương, hoặc delta ít nhất 2 điểm;
  empty không giảm quá 2 mẫu và timeout M3 không tăng quá 3 mẫu.
- M3 P95 chỉ cảnh báo. Latency-only cần CI lower lớn hơn -1 và timeout giảm
  ít nhất 3 mẫu hoặc P95 giảm ít nhất 2 giây; giữ empty/timeout guard.
- T9 cần CUDA đo thật: P95 tối đa 25 giây, timeout tối đa 2%, watchdog 30 giây.
- Giữ gate legacy và v3; không suy tốc độ CUDA từ M3 hoặc claim quality từ test.
- Mỗi thí nghiệm một yếu tố, cùng IDs với control; code và test flag trước chạy.
- Không ghi đè output cũ; resume chỉ khi provenance giống hệt.
- Chỉ một job model trên Mac; job dài detached qua launch_job/detach_job.
- Ưu tiên job đủ điều kiện: T2, T4 L3/L4, T5, T6, T7, T8, T10.
- CPU code/test/audit làm trong lúc model chạy; source đang dùng phải bất biến.
- Queue trong state có id, command, reason và conditions; Mac không rảnh nếu
  còn job model hợp lệ. T8 dừng nhánh sau 5 discard liên tiếp, không áp plateau cũ.
- T009 ASR train đã được chấp nhận; không chạy lại vì lỗi vệ sinh log cũ.
- Mỗi model run đúng một dòng journal và tối đa một summary JSON; run.json
  giữ provenance. Không tạo plan/launch/reservation/receipt/preflight riêng.
- Held-out journal ghi trước chạy và trỏ tới run.json/summary hoàn tất sau đó;
  không sửa lịch sử hoặc thêm dòng thứ hai cho cùng run.
- Sau mỗi task/job xong: atomic state, HANDOFF, commit và push; kiểm kết quả Kaggle.
- HANDOFF tối đa 80 dòng, tiếng Việt có dấu cách và câu đầy đủ, theo mẫu v4.
- Diagnostic tối đa 40 dòng; log chỉ tail5; chi tiết mẫu chỉ lưu local gitignored.
- Không in raw transcript/trace, trừ một mẫu train/dev-A đang được soi cụ thể.
- Trước code commit: full unittest với LIFEMATE_DATA_ROOT, Ruff lint và format.
- Không commit data/audio/weights/raw/secret; journal aggregate là ngoại lệ.
- Đường dẫn mới trong code/docs/test phải tương đối; dữ liệu qua LIFEMATE_DATA_ROOT.
- Ngoại lệ user03/11: heartbeat mỗi1 giờ trong chat này để lưu HANDOFF rồi tiếp tục.
  Không tự thêm lịch khác hoặc backup định kỳ; tôn trọng pause/stop mới nhất.
- Lỗi lặp ba lần: ghi blocker, chuyển task khác, quay lại đúng một lần.
- Kaggle private: chỉ train đã lọc hoặc dev-A, không dev-B/validation/nhãn/final_state.
- Có credential thì tự chạy tài khoản được cấp; thiếu thì chuẩn bị job và tiếp việc khác.
- Chỉ dùng nhãn acc1 đến acc6 trong tài liệu; credential luôn ở ngoài repo.
- Không có hạn ngày. Khi user dừng, lưu HANDOFF và dừng; không tự resume.
