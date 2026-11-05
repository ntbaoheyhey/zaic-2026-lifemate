# Research v11 — 05/11/2026

## R

- **Ưu tiên tool/argument.** R1 lọc schema gold chỉΔ+0,2924,CI[-2,6974;3,3189], dừng. R2 có17/38field copyable nhưng0unsupported actual ID, chưa đạt cổng retry. [ToolLLM, Qin et al.,2023](https://arxiv.org/abs/2307.16789).
- **Dữ liệu mới:** [STaR, Zelikman et al.,2022](https://arxiv.org/abs/2203.14465) pilot64×4 có41/256lượt đúng mới, cứu13/44greedyfail. Review giữ34/37; render E5 còn23quỹđạo/53pair. Ba job mở rộng chạy trên acc8/6/7. Đây là hiệu suất tạo dữ liệu, chưa phải tăng điểm model.
- **Grounding quan trọng hơn hash:** hash không bao phủ mọi free text. Loại3/13R3nongold và252R4alias thiếu nguồn. R4 mới3092quỹđạo/773nguồn replay/hash đạt; E5 giữ1177/3648pair. Main+R4 hết mâu thuẫn target. KhôngTTS.
- **Dừng sớm:** 69/70lượt thiếu call kết thúc bằng1token dù còn budget. R23 có8greedyfail là exactgoldprefix,6được phủ bởi SFTmix,0EOSconflict. [ReAct,Yao et al.,2022](https://arxiv.org/abs/2210.03629); [DAgger,Ross et al.,2010](https://arxiv.org/abs/1011.0686). Chưa chứng minh nguyên nhân hoặc lợi ích reminder.
- **Sampler:** mix1971quỹđạo/5935pair/156empty. Seed2026 tại128microbatch chỉ3pairR3mới; không đổi seed/recipe và không suy tác dụng riêng R3 từ pilot ngắn.
- **Mac backward không đạt:** frozenprefix31 giúp32token đạt, nhưng128token lossrelative0,0018844>0,001; FP32/force-fused không sửa được. Giữ cổng, dừng phương pháp. [Apple MLX0.32.4,2026](https://raw.githubusercontent.com/ml-explore/mlx/v0.32.4/mlx/fast.cpp) chọn kernel theo `in_grad_tracing()`.
- **CUDA độc lập:** probe02 acc4 private đã gửi16:10VN;900s notebook/600sworker, dự phòng0,5trong2GPUh, không lưu candidate. CPU2/preflight4/775unittest/Ruff549 đạt. Cần bốn mốc32/128/2743/8068đạt rồi mới pilot; chưa có model mới. Protocol chỉ chuẩn bị, không thực thi.
- **R29 portability:** [LoRA,Hu et al.,2021](https://arxiv.org/abs/2106.09685) và source PEFT/MLX: transpose A/B, scale=alpha/rank.8caCPU actualmodules đạt, maxrelativeFP32=2,24e-7/FP16=2,24e-4. Không bitexact; chưa kiểm main quantized hoặc checkpoint thật. Có thể giúp chấm cặp Mac, không suy điểm CUDA.
- **R30 ASR:**25mẫu tăng khi dùng goldtext gồm13wrongtool/8wrongargument; chỉ16/25đúng hoàn toàn,10mẫu khác giảm. Chênh7,61đ không phải mức n-best sẽ đạt. [Qwen3-ASR docs,HF/Qwen,2026](https://github.com/huggingface/transformers/blob/main/docs/source/en/model_doc/qwen3_asr.md) hỗ trợ context nhưng chưa chứng minh tên riêng chi phối lỗi. Không chọn tham số theo dev-A.
- **Tiếp:** poll4job sau16:25VN, kiểm output probe; pilot chọn checkpoint bằng heldout150 agent CIlo>0. Không trainfull/BEST/submission. Bằng chứng và nguồn: R-FINDINGS đếnR11-0145, r-sources; R-NOW giữ trạng thái hiện hành.
