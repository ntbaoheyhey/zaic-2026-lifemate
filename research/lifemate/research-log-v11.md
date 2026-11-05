# Research v11 — 05/11/2026

## P
BEST đã đổi sang MMR: Kaggle30,558 vs E527,405 (+3,153;CI95[-1,205;7,748]); timeout3→2,emptyđúng6→8/11,falseempty8/8. Cả hai BEST đồng bộ; CI vẫn cắt0. Pipeline-02 đủ634, validate PASS, public26,44; Docker build/CPU/tar PASS, còn GPUcontainer/A30. Chưa có điểm public mới cho MMR.

P2 audio: BM25 +5,336 nhưng false-empty8→12; quota +5,007 nhưng CIlo−0,808; anchor +3,362 nhưng CIlo−2,489: đều bị loại. Repair P4 gold+0,526 dưới cổng+1. Không đổi ngưỡng theo dev-A.

[Carbonell & Goldstein1998](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf): MMR gợi ý chọn demo vừa liên quan vừa đa dạng. MMR gold40,717 vs31,469 (+9,248;CI[3,399;15,438];false-empty7/7); audio29,723 vs23,863 (+5,860;CI[−0,061;12,076];false-empty10/8), đủ P3. CPU ranking p95 13,90ms,598case tokenparity PASS; không suy CUDA/A30.

P3 E5/MMR152 COMPLETE17:00; source/hash/runtime và retention PASS; đã promote lúc người dùng cho tiếp tục18:13. Giữ khi gain≥2,timeout không tăng,empty đúng giảm≤2. Public/Docker đã nối exact retained reference;767unittest/Ruff và pinnedCPU PASS. PublicCPU2 dùng2inputthật×2arm,4ToolEnv/4actualcalls PASS với ASR/LLM giả lập, không phải đo chất lượng. P5 đãpush2shard317 privatev1 acc6/8 lúc18:20/18:22; CPU2/preflight4/idle/quota/source PASS; đang chờ terminal.

Research45 Kaggle:37/38wrongtool có selectiontrace (1timeoutunknown),23/51tool bỏsót đãcódemo,28vắng;14mẫu đủmọitool thiếu trongdemo,23mẫu cònthiếu. Không shrink context;2/8falseempty đãcó đủtool. Chỉ là liên hệ,không chứng minh gain; tiếp tục kếhoạch semantic train-heldout đã đăng ký.

Research44 Kaggle:gain3,153 gồm wrongtool+1,206;argument+1,112;extracalls+0,988;correctgroup−1,118. Còn38wrongtool/36argument;falseempty8/8 gồm3mới/3cứu/5cũ. Chỉ là taxonomy mô tả, không nhân quả. Research36–39 Mac: audio còn40lỗi tool/36argument/10false-empty;5mẫu trước đúng nay sai làm mất3,289đ.26/60tên tool bị bỏ sót đã có trong demo; không thấy literal demo-only trong41string mismatch. Những thống kê này không chứng minh nguyên nhân hay dùng để chỉnh dev-A.

[Chang & Manning2012](https://aclanthology.org/L12-1122/) và [Stanford SUTime](https://stanfordnlp.github.io/CoreNLP/sutime.html) gợi ý tách biểu thức thời gian, mốc tham chiếu và chuẩn hóa. Research40–42:9timestamp đều sai thời điểm;3nguồn/3field đổi cue quaASR,3nguồn/6field giữcue,clock giữ6/6. Trainmix phủ173/221nguồn temporal;43/48nguồn thiếu có trajectoryR4 quá dài. Research43: prefix32 của pilot cố định chứa6temporalpair/4loại argument, so full515/5935pairs; chỉ là exposure,không suy learning/gain. Giữ nguyên recipe/seed; đã giao R.

Bước tiếp: P5 public634, kiểm make_submission/validate, Docker. R đãresume:controlE5h150 tiếp32mẫu bằng snapshot cốđịnh;pilot CUDA đãexport step4/8; giữ recipe E5 đã đóng băng, chưa có điểm model mới. [Lu2022](https://aclanthology.org/2022.acl-long.556/) sinh arm đảo thứ tự, chỉ thử sau MMR bị loại và lượt R; phải thắng BM25. [Wang2024](https://arxiv.org/abs/2402.05672) sinh kế hoạch semantic117,65M sau đó, chưa nạp. Không train full.

## R
Chờ R cập nhật mục riêng.
