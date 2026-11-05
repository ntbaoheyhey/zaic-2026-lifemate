# Research v11 — 05/11/2026

## R

- R1 tool retrieval: train-heldout recall97.39% nhưng schema thực còn76%; Mac goldΔ+0.2924,CI[-2.6974;3.3189]. Dừng,flag off;R8 cũng không đạt. [ToolLLM,Qin et al.,2023](https://arxiv.org/abs/2307.16789).
- R2 ID grounding:17/38field copyable,14/32mẫu chỉcopyable;0unsupported actual ID. Chưa đủ cổng retry.
- R3 [STaR,Zelikman et al.,2022](https://arxiv.org/abs/2203.14465):64x4complete,41/256newcorrect=16.02% passes15% gate,rescues13/44greedyfail. Review keeps34/37;E5render23/53pairs.37pairs duplicate,7alternative targets,9newterminal prompts. Data yield only,not modelgain.
- R17/18:70lượt thiếu call,69dừng1token dù còn budget;không có length/timeout. [ReAct,Yao et al.,2022](https://arxiv.org/abs/2210.03629) gợi ý kiểm action tracking,chưa chứng minh reminder giúp.
- R19 kiểm EOS target:không thấy terminal/continuation conflict,nhưng7nhóm prompt có nhãn R4 thêm tên thiếu nguồn. Sửa grounding chỉ nhận tên từ input/observation đã thấy,không nhận từ kết quả tương lai.
- R4 mới:loại252alias thiếu nguồn;3092quỹđạo/773nguồn qua replay/hash,120empty,30numeric,2time;text-only,chưaTTS. E5 render02 giữ1177quỹđạo/3648pairs/93empty;main+R4 mới0nhóm target mâu thuẫn. Đây là sửa đúng dữ liệu,chưa có điểm agent.
- R20:canonicalhash omitsfree text;full64review13nongold keeps10/excludes3,without changing R3gate. CUDA smoke04:8/8replay,41calls,0timeout;maxprefill3.88s aftersyntheticwarmup132.83s;3correct/1unique. RuntimegatePASS.
- R9 cân bằng main theo mode là phương án chưa train;main hiện771/2234. AuditR13 không chứng minh cần đổi sampler;không tự đổi từ quan sát số cặp.
- R7/R25–27: Mac autodiff bắt đầu lệch ở attention layer3. Tách frozen prefix31 giúp 32token đạt (lossrelative0.00024204), nhưng128token vẫn0.00188441>0.001. FP32 attention/force-fused không sửa được; dừng backward Mac cho phương pháp hiện tại, không nới cổng. [Apple MLX0.32.4,2026](https://raw.githubusercontent.com/ml-explore/mlx/v0.32.4/mlx/fast.cpp): kernel phụ thuộc `in_grad_tracing()`.
- R15/16 chunk GDN:FP32 đạt nhưng actualhead FP16 kgradient lệch0.00354/0.00340>1e-3;giữoff,chặn probe. Chi tiết r11-chunked-gdn-audit.md.
- R5 trainer/resume/export và heldout150 evaluator đã có. CUDA probe độc lập final-block rank4/239616params, 32→128→2743→8068token, không lưu candidate, tối đa15phút/0.5GPUh trong tổng2GPUh. CPU2 đúng pip/preflight4/775unittest/Ruff549PASS; chưa GPUprobe hoặc train. Chọn checkpoint bằng heldout150 agent CIlo>0, không theo loss.
- R23 [DAgger,Ross/Gordon/Bagnell,2010 preprint](https://arxiv.org/abs/1011.0686):64greedy have13shortstops;8exactgoldprefix,6covered by plannedSFTmix and2over8072;0EOSconflicts. No proof main saw exactprompts;no recipechange.
- R24 sampler seed2026:128microbatches chỉ3pair R3 mới trong5935pair; không đổi seed/recipe, pilot ngắn không tách được tác dụng riêng R3. [STaR,2022](https://arxiv.org/abs/2203.14465).
- Next:3job sinh dữ liệu đang chạy acc8/6/7; CUDAprobe chờ freshinventory acc4 (main metadata SHA verified), sau đó atomicclaim. Giữ E5/cổng cũ; không trainfull.
- Evidence: R-FINDINGS R11-0081..0140; R-NOW giữ trạng thái hiện hành. Các số trên là chất lượng dữ liệu/khả năng chạy, chưa chứng minh tăng điểm model.
