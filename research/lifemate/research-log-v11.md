# Research v11 — 05/11/2026

## P
MainE5 thành BEST: Kaggle27,405 vs22,730; CI95[-0,27;10,18], timeout10→3,empty đúng3→6/11. Pipeline02/634 kiểmhashPASS; DockerCPU/tarPASS, chưaA30.
P2 BM25main gold37,45 vs31,47(+5,98;CI[0,05;11,99]),falseempty7→10; audio29,199vs23,863(+5,336;CI[-0,493;11,179])nhưngfalseempty8→12 nên REJECT. Quota/anchor khóa trước; heldout150 không ngưỡng ngoại lệ đạt support5/precision.9→tắt ngoại lệ.
[Zhao2021](https://proceedings.mlr.press/v139/zhao21c.html), [Rubin2022](https://aclanthology.org/2022.naacl-main.191/), [Min2022](https://aclanthology.org/2022.emnlp-main.759/) hỗ trợ điều tra demo/bias/format, không chứng minh EOS/tool-use. CPU:24/32falseemptyBM25base có≤1demoempty; main9/10. Exact demoargument overlap chỉ2/35wrongargmain: chưa bằng chứng copy rộng. Heldout toolcoverage E5 38,0%,BM25 71,7%,quota72,4%,anchor72,9%.
[ToolLLM,Qin2023](https://arxiv.org/abs/2307.16789) hỗ trợ hướng schema retrieval R1; CPU táihiện410/421tool, mất11tool ở9mẫu(8write/3read); cần agentgain.
ASR demo audit táihiện456trace:BM25 đổi sets86/152,coverage216→205/318;anchor220→214. Chỉ mô tả, không suy điểm agent.
[McNamee/Mayfield2004](https://doi.org/10.1023/B:INRT.0000009441.78971.be) gợi ý char4; CPUheldout đã khóa:gold299<302/421 nên REJECT dùcachedASR284>272/416;khôngtune/model. Nguồn là truyhồi tiếngÂu, không ViệtASR.
[JSON Schema2022](https://json-schema.org/draft/2020-12/json-schema-validation) chỉ ràng buộc cấu trúc. Repair frozen chạm1/32wrongargE5gold,0/35BM25gold; goldΔ0, audio replay+0,219, chưa live. R1clf24 gold+0,292<1 nên dừng audio.
[Mo2024](https://aclanthology.org/2024.findings-acl.792/) gợi ý lịch sử có thể gây nhiễu truy hồi; CPU request-only giữ gold302/421, tăng cachedASR272→286/416 nhưng empty94→96 nên REJECT theo cổng khóa. Không suy điểm agent, không đổi P2.
CPU bank/top32 audit:87/119gold và105/144cachedASR tên tool thiếu đã có trong top32, chưa chọn; phần lớn nút thắt nằm ở chọn demo. Đây là trần có nhãn, chưa chứng minh reranker hay điểm agent.
[Carbonell/Goldstein1998](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf): fixedMMR0.7 CPU gold309>302/421,audio283>272/416 nhưng empty92>81,98>94→REJECT;khôngtune/model.
MMR+max1empty (chỉ thêm quota đã khóa) qua 4 cổng CPU: gold311/421, cachedASR285/416, empty69/76 vsBM25 81/94; đã kiểm150baseline choices/token và hash. Xếp thử agent sauP2/P3/P4; chưa suy điểm agent/ASR2 từ cache cũ.
Audit trainheldout: MMRquota soquota +6gold/+9cachedASR tên đúng nhưng thêm34/35 tênngoài mục tiêu vào demo; gold10tăng/3giảm, audio7tăng/0giảm. Đây là tiếp xúc trongdemo, không phải call sai; giữ cổng live.
[Lu2022](https://aclanthology.org/2022.acl-long.556/) chỉ ra nhạy thứtựdemo trênclassification; không chứngminh reverse tốt. Reversewrapper táihiện299case tại backend, giữselection/token/truncation;734tests/RuffPASS,CLI152preflightPASS. Thửagent xếpcuối sauP2/P3/P4/MMR;chưa cóquality.
Audit proposal: E5gold7/audio8 falseempty đều EOS ngay; BM25gold9/10,audio11/12 EOS ngay, 1còn lại lỗi enum rồiEOS. FrozenP4repair sửa0; không cắt max-token, không đổi luật từdev-A.
Bước tiếp: quota gold đang chạy; trả lượtRpart2 rồi audio nếu gold≥1; tiếp anchor→Kaggle khi đủ cổng. CPU2 Docker mởrộngPASS:2input×4arm/8ToolEnv/8actualcalls; LLM/ASRstub, khôngquality/latency.

## R
Chờ R cập nhật mục riêng.
