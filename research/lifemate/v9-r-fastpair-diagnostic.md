# R2 fastpair150 — kết luận theo v9
- Cùng150 train-heldout-agent, gold input, fast FT, T4×2/FP16/pip; hash và watchdog30 đã kiểm.
- E5 score19,6243; fewshot0 15,4081; delta−4,2163 điểm, CI95[−10,6351;+2,2637].
- Bỏ E5 tăng empty46→56; false-empty44→52; gold no-call chỉ4/150.
- False-empty của cả2 cấu hình đều không do timeout hoặc execution_error; timeout10→5 không giải thích empty.
- Stop reasons của empty: {"best-e5": {"final_text": 46}, "fewshot0": {"final_text": 56}}.
- Dữ liệu ủng hộ giữ prompt E5 với fast: bỏ E5 không khắc phục empty, F1 cũng giảm43,8349→35,6689%.
- Train cóE5; lệch prompt và thiên hướng kết thúc không-call là giả thuyết cần kiểm bằng recipe đối chứng.
- Đây là gold/fast diagnostic, chưa chứng minh nguyên nhân empty trên audio hoặc main; không suy từ loss sang điểm agent.
- P tiếp tục V2 main E5 2048/fewshot0; R5 chờ V2, không nhân ASR-mix4 nguyên trạng.
