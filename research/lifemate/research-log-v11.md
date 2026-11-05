# Research v11 — 05/11/2026

## R

- R1 tool retrieval: train-heldout recall97.39% nhưng schema thực còn76%; Mac goldΔ+0.2924,CI[-2.6974;3.3189]. Dừng,flag off;R8 cũng không đạt. [ToolLLM,Qin et al.,2023](https://arxiv.org/abs/2307.16789).
- R2 ID grounding:17/38field copyable,14/32mẫu chỉcopyable;0unsupported actual ID. Chưa đủ cổng retry.
- R3 [STaR,Zelikman et al.,2022](https://arxiv.org/abs/2203.14465): pilot64×4,hiện48nguồn/24trong192lượt đúng mới. Part3 đang chạy sau khi P quota-audio trả khóa11:42:28. Cổng frozen≥15% chỉ xét khi đủ64;không mở rộng theo phần.
- R17/18:70lượt thiếu call,69dừng1token dù còn budget;không có length/timeout. [ReAct,Yao et al.,2022](https://arxiv.org/abs/2210.03629) gợi ý kiểm action tracking,chưa chứng minh reminder giúp.
- R19 kiểm EOS target:không thấy terminal/continuation conflict,nhưng7nhóm prompt có nhãn R4 thêm tên thiếu nguồn. Sửa grounding chỉ nhận tên từ input/observation đã thấy,không nhận từ kết quả tương lai.
- R4 mới:loại252alias thiếu nguồn;3092quỹđạo/773nguồn qua replay/hash,120empty,30numeric,2time;text-only,chưaTTS. E5 render02 giữ1177quỹđạo/3648pairs/93empty;main+R4 mới0nhóm target mâu thuẫn. Đây là sửa đúng dữ liệu,chưa có điểm agent.
- R20:9/26accepted R3 rawstates khác chỉtextfield. ToolEnv canonical hash loại free text;proxy score1 không chứng minh bảo toàn nghĩa (đã thấy bỏ “không đường”). Đã review10nonexact:giữ7,loại3SFT(2thiếu không đường,1thiếu nhé trong lời nhắn);full64pending,cổng R3 khôngđổi.
- R9 cân bằng main theo mode là phương án chưa train;main hiện771/2234. AuditR13 không chứng minh cần đổi sampler;không tự đổi từ quan sát số cặp.
- R7 backward:MLX sequential GDN từng lỗi Metal499000. Plan03 mới32→128matched→whole2743→max8068;CPU source/mask PASS,chưa modelprobe. [Apple source](https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/models/gated_delta.py).
- R15/16 chunk GDN:FP32 đạt nhưng actualhead FP16 kgradient lệch0.00354/0.00340>1e-3;giữoff,chặn probe. Chi tiết r11-chunked-gdn-audit.md.
- R5 fixed-update trainer/resume và export checkpoint đã có;CPU stock-loader roundtrip giữ nguyên output;740unittest/Ruff531PASS;curation chặn review thiếu/stale. Chưa CLI launch hay realtrain. Chọn checkpoint bằng heldout150 agent CIlo>0,không theo loss.
- Tiếp:hoàn tất R3→aggregate/replay/render/semantic audit;nhường P anchor→R7. Giữ E5 đến khi P giữ prompt mới;không train full nếu thiếu đúng lệnh người dùng.
- Bằng chứng: R-FINDINGS R11-0081..0092;outputs/v11-r19-target-conflicts-grounded-cpu-02.json;outputs/v11-r20-free-text-state-audit-01.json;outputs/v11-r7-launch-plan-03.json.
