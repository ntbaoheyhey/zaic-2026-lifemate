# Research v11 — 05/11/2026

## R

- **R1/R2:** lọc schema không qua cổng (Δ+0,2924; CI[-2,6974;3,3189]); nhóm ID ngoài nguồn bằng 0 nên không thêm retry. Không chạy lại các nhánh này.
- **Dữ liệu:** theo [STaR, Zelikman et al., 2022](https://arxiv.org/abs/2203.14465), R3 pilot có 41/256 quỹ đạo đúng mới; mở rộng giữ 549 quỹ đạo sau review. E5 render còn 427/1.188 cặp, trong đó 116 call không trùng tập trước. R4 grounded bỏ 252 alias thiếu nguồn. Dữ liệu mới chưa được train trong pilot đã khóa.
- **R5 hoàn tất:** main, checkpoint 4 và 8 đều 24,6141/heldout150 gold Mac; Δ0, CI95[0;0], không timeout/lỗi. Hash runtime/model, actual calls và state đã đối soát. Pilot 8 update/32 microbatch không chứa call R3 mới; không đủ để kết luận về SFT/STaR đầy đủ. Không export checkpoint.
- **R6 dừng tại cổng:** [HyPoradise, Chen et al., 2023](https://arxiv.org/abs/2309.15701) gợi ý lợi ích của nhiều bản ASR. Bản sampled cố định cứu được 4 lỗi từ theo oracle TRAIN16, nhưng agent thật giảm 29,1667→27,9167 (Δ−1,25; CI[-3,75;0]); 0 thắng/1 thua/15 hòa, không timeout/lỗi/false-empty. 32 hash và 60 actual calls hợp lệ; 74 đoạn ASR chính giống nhau. Không chạy heldout150 hay sweep.
- **Đo đúng mục tiêu:** [SemDist, Kim et al., 2021](https://www.isca-archive.org/interspeech_2021/kim21e_interspeech.html) là nguồn cho việc tách WER và hiệu quả downstream. [ToolSandbox, Lu et al., 2024/2025](https://machinelearning.apple.com/research/toolsandbox-stateful-conversational-llm-benchmark) nhấn mạnh trạng thái trong quỹ đạo. Các chỉ số phụ ở đây không thay cổng điểm agent.
- **R31/R41 CPU:** đã có block đối chứng 13 nguồn sau render MMR/cap, mỗi nhánh 48 cặp/1.502 token học; 12 chuỗi action khác nhau, 4 chỉ đổi thứ tự. Giúp đo dữ liệu mới mà giảm nhiễu do nguồn/lượng học. Prompt compute vẫn khác nhẹ; chưa có tăng điểm model. [Đề xuất](r11-r31-coverage-proposal.md) ghi rõ phần common/no-call/sampler cần chuẩn bị trước một pilot mới; không tự mở GPU/full train.

Bằng chứng: R-FINDINGS đến R11-0190. R1–R6 terminal; khóa R nhả 20:34:12 VN cho P. Code ASR trước đó qua 797 unittest (7 torch skips) và Ruff; lượt này chỉ CPU audit và tài liệu, không đổi code runtime.
