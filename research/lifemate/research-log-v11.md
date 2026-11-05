# Research v11 — 05/11/2026

## P
Main E5 là BEST: Kaggle 27,405 so với 22,730 (+4,675; CI95 [−0,275;10,176]); timeout 10→3, empty đúng 3→6/11. Pipeline-02 đủ634, validate PASS, public26,44; Docker build/CPU/tar PASS, còn GPUcontainer/A30. Chưa có gain Kaggle mới sau P1.

P2 audio: BM25 +5,336 nhưng false-empty8→12; quota +5,007 nhưng CIlo−0,808; anchor +3,362 nhưng CIlo−2,489: đều bị loại. Repair P4 gold+0,526 dưới cổng+1. Không đổi ngưỡng theo dev-A.

[Carbonell & Goldstein1998](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf): MMR gợi ý chọn demo vừa liên quan vừa đa dạng. MMR gold40,717 vs31,469 (+9,248;CI[3,399;15,438];false-empty7/7); audio29,723 vs23,863 (+5,860;CI[−0,061;12,076];false-empty10/8), đủ P3. CPU ranking p95 13,90ms,598case tokenparity PASS; không suy CUDA/A30.

P3 E5/MMR152 đã push private15:19acc5 sau CPU2/preflight4/privacy/source/quota PASS; đang chạy. Giữ khi gain≥2,timeout không tăng,empty đúng giảm≤2. Public/Docker đã nối exact retained reference;767unittest/Ruff và pinnedCPU PASS. PublicCPU2 dùng2inputthật×2arm,4ToolEnv/4actualcalls PASS với ASR/LLM giả lập, không phải đo chất lượng. P5 chuẩn bị2shard317; chưa push trước cổng.

Research36–39: audio còn40lỗi tool/36argument/10false-empty;5mẫu trước đúng nay sai làm mất3,289đ.26/60tên tool bị bỏ sót đã có trong demo; không thấy literal demo-only trong41string mismatch. Những thống kê này không chứng minh nguyên nhân hay dùng để chỉnh dev-A.

[Chang & Manning2012](https://aclanthology.org/L12-1122/) và [Stanford SUTime](https://stanfordnlp.github.io/CoreNLP/sutime.html) gợi ý tách biểu thức thời gian, mốc tham chiếu và chuẩn hóa. Research40–42:9timestamp đều sai thời điểm;3nguồn/3field đổi cue quaASR,3nguồn/6field giữcue,clock giữ6/6. Trainmix phủ173/221nguồn temporal;43/48nguồn thiếu có trajectoryR4 quá dài. Research43: prefix32 của pilot cố định chứa6temporalpair/4loại argument, so full515/5935pairs; chỉ là exposure,không suy learning/gain. Giữ nguyên recipe/seed; đã giao R.

Bước tiếp: terminal P3→chấm→giữ/loại→public nếu đạt. R giữ Mac/controlE5h150 và pilotCUDA32 đã qua số học/preflight, chưa có điểm model mới. [Lu2022](https://aclanthology.org/2022.acl-long.556/) sinh arm đảo thứ tự, chỉ thử sau MMR bị loại và lượt R; phải thắng BM25. [Wang2024](https://arxiv.org/abs/2402.05672) sinh kế hoạch semantic117,65M sau đó, chưa nạp. Không train full.

## R
Chờ R cập nhật mục riêng.
