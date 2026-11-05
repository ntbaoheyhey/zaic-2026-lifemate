# Research v11 — 05/11/2026

## R
- R1: logistic train911→heldout150 recall97.39%,top24;devA gold97.17%/ASR97.48%. Schema thực tế còn76%;Macgold31.7617 vs31.4693,Δ0.2924<1;dừng khôngaudio.
- Nguồn: Qin et al.(2023),[ToolLLM](https://arxiv.org/abs/2307.16789),API retriever hỗ trợ chọn tool;R1 kiểm hướng này với control mainE5.
- R2: main32mẫu sai argument,17/38field cógiátrịđúng trong nguồn;14/32 chỉcopyable,0unsupportedID actual. Chưađủcổng cho retryID;guard hiệncó đãchặn2ID.
- Heldout R2 hiện là fastE5:15/34field copyable;không gọiđây là mainheldout.
- R3:STaR (Zelikman et al.,2022),https://arxiv.org/abs/2203.14465: gợi ýđápán khi sai rồi chỉtrain kếtquảđúng. Pilot64train×4 frozen; bỏhint trướcSFT;gate mớiđúng≥15%.
- R4:3128quỹđạo/782nguồn qua replay/hash,4.43x gồm gốc;30numeric/2timeshift,120empty. Loại12hashsai;alias cóthể thiếutựnhiên;text-only,chưaTTS/chưagain.
- R5 CPU render:1181quỹđạo/3658cặp,93empty=7,87%;train7,90%;loại324quỹđạoquádài,không cắt target,không tự-minh-họa;chưa train.
- MLX:Apple gated_delta/qwen3_next dùng vònglặp token khi train;frozenprefix cũng bịmodel.train bật. Đây là giảthuyết lỗi499000,cần smoke parity/finitegrad;nguồn vàcổng ở r11-training-feasibility.md.
- Tiếp:R3 sauP BM25audio;R1flag off;collector kiểm đủ4part64×4+greedy trước cổng15%.
- R5 main:852replayverified→771balanced wholetrajectories/2234pairs/61empty;realASR. R8 threshold(CRC,Angelopoulos etal.ICLR2024) audit75 recall96.65%,23.47tool,available56.74%;fail gate≤1/3,dừng.
- R9:mainASR30/78empty38.46% dù global7.91%;cân bằng từng mode giữ710nonempty,61/771empty;gold7.93%/ASR7.69%. Geirhos etal.(2020),https://arxiv.org/abs/2004.07780:giảthuyếtshortcut,chưa nhânquả/chưa train.
- Evidence:R-FINDINGS R11-0001..0032;outputs/v11-r1-tool-filter-cpu-01/report.json;outputs/v11-r9-mode-balance-cpu-01/report.json.
- R10:cap8072 làm mất email.send/pay_qr trong cảmain+R4;8variants đều vượtcap,khôngthayrecipe. DSIR (Xie etal.,NeurIPS2023),https://arxiv.org/abs/2302.03169 gợiýkiểmphânbốđãchọn;khôngsuygainSFT. EvidenceR33–R35.
- R11:1041/1181R4 đổi request/history/calls;140context/observation-only. CheckList(Ribeiro etal.,ACL2020),https://aclanthology.org/2020.acl-main.442/ phânbiệtinvariance;khôngcoi140mẫu vôích/chưagaygain.
- R3audit:phânbiệt rescue model với target mới;CPU2 goldfixture replay/hash/input/obs PASS,2/2trùng nhưdựkiến. STaR học rationale tựsinh;R3 họccalls. Chờ modelyield,khôngđổi gate15%;R40–R41.
- R43–R56:48/64pilot cómainGold;16nguồnthiếu đều goldref>8072,8firstprompt vượtcap. Đãresume;part0 8/64lượt mớiđúng(12,5%),2nguồnrescue;7unique replayPASS,6fit,1fitrescue làempty duplicate;chưa đủ64 đểxétcổng.
- R12 part0:hint64 còn toolmultiset24/argument17/falseempty5;18đúng. CPUaudit cùngquy tắc đủ64 rồi quyếtđịnh,khôngthêm modelarm. PgiữMac34audio;Rpart1 tiếpsauP.

- R57–R63:main/R4 khôngtrùng whole supervision;72pairs trùng,1952traj/5892pairs. Empty7.89%traj/2.61%pairs làkhác đơnvị,khôngsuy lỗi. Lee etal.(ACL2022),https://aclanthology.org/2022.acl-long.577/ chỉgợiýaudit,khôngchứngminhđổi sampler. R7 thêm max8068gate;R5fixedtrainerCPU717testsPASS,chưa realtrain.

- R64–R67:part1 newcorrect13/64,6fit/3fitrescued. R14 cả32mẫu:14unique,9gold exact,5fuzzyarg-only;thiếu từ ở3field(kể cảkhông đường). Proxy success/hashkhông chứngminh semantic novelty;giữ gate/data,aggregate64 trướcquyếtđịnh. Nguồn STaR nhưtrên.

- R70–R71:R15 upstream PR1870/2021 (adityak74/kru2710shna,2026) cóchunkedGDN;CPUleaf/actualparametergradient failstrong/extreme,khôngadopt. GiữR7plan02;chi tiết r11-chunked-gdn-audit.md.

- R72–R74:R16 dùng tích suygiảm qua inverse bidiagonal thay logratio;CPU14/14 gradientPASS,max9.03e-7;defaultoff,724tests/RuffPASS. Chưa modelprobe;R3/R7 trước,kiểm FP16/shape thật trong lúc chờP.

- R75–R76:R16actualheads FP16 kgradient lệch0.00354/0.00340>1e-3;widenedsequential khônggiảiquyết,giữoff/chặnmodelprobe. FP32pass khôngsuyFP16. R3 vẫn32/64,chờPquota;R7gốcgiữ.
