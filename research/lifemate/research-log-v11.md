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
- R7:correctedprefix32 lossrel0.00034359PASS/prefix16;blanket32FAIL0.00100347,rawgradientdifference0.00494>0.001. Matched128/whole/pilotblocked. Nestedempty fix751tests/Ruff536PASS. [Apple MLX0.32.4,2026](https://raw.githubusercontent.com/ml-explore/mlx/v0.32.4/python/mlx/nn/layers/base.py). Plan05complete;no gate relaxation. Separate1blockfallback CPU topologyPASS(prefix31/14adaptertensors/noGDN);isolatedblock eval/train gradient exact. Tiny32queued afterP;wholeprompt and quality unknown.
- R15/16 chunk GDN:FP32 đạt nhưng actualhead FP16 kgradient lệch0.00354/0.00340>1e-3;giữoff,chặn probe. Chi tiết r11-chunked-gdn-audit.md.
- R5 fixed-update trainer/resume và export checkpoint đã có;CPU stock-loader roundtrip giữ nguyên output;740unittest/Ruff531PASS;curation chặn review thiếu/stale. Chưa CLI launch hay realtrain. Chọn checkpoint bằng heldout150 agent CIlo>0,không theo loss.
- R23 [DAgger,Ross/Gordon/Bagnell,2010 preprint](https://arxiv.org/abs/1011.0686):64greedy have13shortstops;8exactgoldprefix,6covered by plannedSFTmix and2over8072;0EOSconflicts. No proof main saw exactprompts;no recipechange.
- Next:3generation shards afterfreshquota/source/atomicclaim;R5runtime stillblocked. KeepE5/frozengates;no trainfull.
- Evidence:R-FINDINGS R11-0081..0114;R-NOW records currentartifacts andpendingwork.
