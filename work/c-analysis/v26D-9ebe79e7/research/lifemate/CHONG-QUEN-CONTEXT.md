# Chống quên context khi server autocompact (áp dụng cho cả D và L)

Codex có thể bị tóm tắt context (autocompact) bất cứ lúc nào. Mọi thứ quan trọng phải nằm **trên file**, không nằm trong trí nhớ của chat.

1. **`<X>-NOW.md`** (D-NOW hoặc L-NOW), ≤ 30 dòng, là trạng thái hiện tại. Gồm:
   - việc đang làm, ghi cả bước con;
   - job đang chạy (account, slug, giờ kiểm tiếp);
   - **một** bước kế tiếp cụ thể;
   - các file đầu ra đã có;
   - đang chờ ai.

   Viết lại ngay **sau mỗi bước có kết quả**, trước khi làm bước tiếp.
2. **`<X>-FINDINGS.jsonl`**, chỉ ghi thêm, không sửa dòng cũ. Mỗi phát hiện một dòng gồm: `id`, `time`, `claim`, `evidence` (số liệu, file, lệnh tái tạo, hoặc link nguồn kèm trích dẫn), `status` (`hypothesis` / `confirmed` / `refuted`). Báo cáo cuối chỉ được dùng những gì có trong file này.
3. **Sau khi bị autocompact**, hoặc khi thấy mình không chắc đang làm gì: dừng, đọc lại theo thứ tự prompt `codex-v10-<X>.md` → `<X>-NOW.md` → 20 dòng cuối của `<X>-FINDINGS.jsonl` → `outputs/handoff/research-v10.json`. Chỉ đọc HANDOFF hay log khi các file trên thiếu thông tin. **Không làm tiếp theo trí nhớ của bản tóm tắt.** Không chạy lại job đã có kết quả.
4. Chia việc thành bước ≤ 45 phút, mỗi bước có đầu ra là file. Đã có đầu ra thì coi như xong, không làm lại.
5. Không in log, JSON hay notebook dài vào chat (dùng `head`, `tail -n 20`, `jq`), để context đầy chậm hơn.
6. Lịch mỗi giờ chỉ trỏ tới `<X>-NOW.md` và prompt, không chứa chi tiết khác.
7. Commit `<X>-NOW.md` và `<X>-FINDINGS.jsonl` sau mỗi mốc. Nếu chat bị mất hẳn, người dùng mở chat mới và nhắn "Bạn là Phiên <X>. Đọc research/lifemate/codex-v10-<X>.md và CHONG-QUEN-CONTEXT rồi tiếp tục".
