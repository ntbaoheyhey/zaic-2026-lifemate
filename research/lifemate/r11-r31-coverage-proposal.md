# R31 — đề xuất pilot đối chứng dữ liệu R3

Pilot R5 cố định đã hoàn tất: checkpoint 4 và 8 đều bằng main trên heldout150, Δ0, CI95[0;0]. Pilot chỉ có 8 update/32 microbatch/1.148 token học và không chứa target call R3 mới. Kết quả này chưa đo được tác dụng riêng của dữ liệu R3. Không kéo dài hay đổi recipe của run đã hoàn tất.

Nguồn: [Zelikman et al., STaR (2022)](https://arxiv.org/abs/2203.14465): “fine-tune on all the rationales that ultimately yielded correct answers”. Nguồn gợi ý học từ quỹ đạo thành công; không chứng minh mức tăng điểm hay tỉ lệ trộn cho LifeMate.

## Những gì đã kiểm bằng CPU

- R3 có 90 quỹ đạo chứa call không trùng dữ liệu E5 trước, từ 60 nguồn. Tất cả có đối chứng cùng nguồn, chế độ gold và số cặp học.
- Ghép thêm điều kiện cùng prompt đầu tiên và đúng tổng token học: còn 17 quỹ đạo/15 nguồn. Chọn một quỹ đạo mỗi nguồn bằng thứ tự hash cố định, không dùng điểm đánh giá.
- Render 15 cặp bằng đúng MMR hiện giữ (lambda 0,7, tối đa một demo empty, ngân sách few-shot 2.048, cap 8.072), loại nguyên cặp nếu một nhánh quá dài: còn **13 nguồn, 48 cặp và 1.502 token học mỗi nhánh**. Không lọt nguồn heldout hoặc tự làm demo.
- 12/13 chuỗi action khác đối chứng; 4 chỉ đổi thứ tự. Theo vị trí có 17 action giống, 9 khác argument và 9 khác tên tool. Đây là khác biệt cấu trúc, chưa chứng minh chất lượng tốt hơn.
- Prompt token là 319.630 và 319.973: lượng token học bằng nhau nhưng compute chưa bằng tuyệt đối. Con số 26 call không trùng chỉ so với corpus E5 lịch sử; chưa khẳng định novelty với toàn corpus MMR.

## Thiết kế cho một pilot mới, chưa chạy

Giữ nguyên block nguồn đã chọn, không lọc lại theo kết quả agent. Hai nhánh đều dùng main checkpoint-000200, cùng MMR, cùng seed, optimizer, LoRA, số update và lịch lấy mẫu. Phần main + R4 grounded chung phải byte-identical giữa hai nhánh. Block so sánh dùng quỹ đạo main gốc ở control và R3 tương ứng ở treatment; cùng nguồn, input ban đầu, số bước và token học. Không cắt mất bước terminal.

Trước khi mở GPU: render/audit phần dữ liệu chung theo MMR, thêm cùng các quỹ đạo no-call theo tỉ lệ train đã khóa (0,079034), khóa sampler để toàn bộ block R3 được học trước lần đo, kiểm hash/target mask/độ dài/source-family exclusion, rồi CPU2 và preflight4. Bộ 13 nguồn hiện tại chỉ là block action để chứng minh đối chứng khả thi, không phải dataset SFT hoàn chỉnh. Chốt ngân sách pilot ≤2 GPU-giờ và provenance trước launch; không kế thừa loss hay checkpoint của run cũ làm quyết định.

Đo cả hai nhánh và main chưa sửa bằng điểm agent trên cùng train-heldout150. Muốn giao P, treatment phải có cận dưới CI95 của delta >0 so với main và so với nhánh đối chứng, đồng thời không tăng timeout/lỗi/trả rỗng sai. Dùng loss và phân loại lỗi làm chẩn đoán; không chọn theo dev-A, dev-B, validation hay public. Chỉ có số Mac thì chưa đổi BEST.

Đề xuất này **không mở lượt GPU mới và không train full**. Train đầy đủ chỉ khi người dùng nhắn đúng “train full”. R1–R6 hiện đã xong hoặc dừng tại cổng; không có job R đang chạy.

Bằng chứng: `outputs/v11-r5-pilot-agent-decision-01.json`, `outputs/v11-r41-source-match-cpu-01.json`, `outputs/v11-r41-mmr-render-cpu-01.json`, `outputs/v11-r41-structured-action-audit-01.json`; script tái tạo tương ứng trong `outputs/`. Findings R11-0184, R11-0188–0190.
