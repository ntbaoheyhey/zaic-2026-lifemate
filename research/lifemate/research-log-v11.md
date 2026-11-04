# Research v11 — 05/11/2026

## R
- R1: logistic train911→heldout150 recall97.39%,top24;devA gold97.17%/ASR97.48%. Schema thực tế còn76%;chờ Mac để đo agent,không suy gain từ recall.
- Nguồn: Qin et al.(2023),[ToolLLM](https://arxiv.org/abs/2307.16789),API retriever hỗ trợ chọn tool;R1 kiểm hướng này với control mainE5.
- R2: main32mẫu sai argument,19/43field cógiátrịđúng trong nguồn;14/32 chỉcopyable,0unsupportedID actual. Chưađủcổng cho retryID;guard hiệncó đãchặn2ID.
- Heldout R2 hiện là fastE5:16/35field copyable;không gọiđây là mainheldout.
- Tiếp:R1 main gold/audio khi PnhảMac;chuẩn bị R3 train64×4 và R4 entity augmentation córeplay.
- Evidence:R-FINDINGS R11-0001..0007;outputs/v11-r1-tool-filter-cpu-01/report.json;outputs/v11-r2-argument-audit-02/report.json.
