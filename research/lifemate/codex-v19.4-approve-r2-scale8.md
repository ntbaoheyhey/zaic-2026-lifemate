> SUPERSEDED by v20. Follow `research/lifemate/codex-v20.md` and `research/lifemate/V20-NOW.md`; this file is history only.

# v19.4: user duyệt chạy lại R2-scale8 (bản manifest đã sửa)

USER-DECISION r2-scale8-corrected: YES (user chọn trên thẻ, 10/11 22:46 VN). Ghi dòng này vào V19-NOW.md và BOARD.

1. Launch ngay đúng 1 lần notebook R2-scale8 đã sửa manifest (đang ở trạng thái CPU READY trong BOARD) và không đổi gì khác:
   giữ nguyên 480 decisions / 39 TRAIN families / 11 apps / config / trainer / base / seed; initial loss scale 8;
   60 attempts / 60 updates, không skip; training tối đa 10800 s, tổng tối đa 4 GPU-giờ. Không retry tự động.
   Chạy verifier hash manifest sớm, trước bước install/download. Nếu fail thì dừng và báo, không tự sửa recipe.
2. Trong lúc GPU chạy thì hoãn audit CPU nhỏ (B66/U35/U36/B67), chỉ làm 2 việc:
   a) refresh job mỗi 15 phút và ghi BOARD;
   b) chuẩn bị sẵn script eval A152 + S2 + tạo file public cho checkpoint R2, để chạy được ngay khi train xong.
3. Gate giữ nguyên: A152 >= 34.393463, 0 execution error, giới hạn S2, public >= 33.25; mức tăng +0.6..+1.2 cần replication.
   Nếu pass gate: báo đường dẫn file public để user nộp.
   Nếu fail: ghi lý do vào BOARD + V19-NOW, đề xuất 1 hướng tiếp (1 đoạn), rồi tiếp tục research.
4. Báo trạng thái không có nghĩa là kết thúc turn. Không dừng cho tới khi có kết quả R2 hoặc user bảo dừng.
