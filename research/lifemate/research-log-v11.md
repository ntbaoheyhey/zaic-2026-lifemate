# Research v11 — 05/11/2026

## P
BEST MMR trên Kaggle T4 đạt **30,558 so với27,405**, tăng3,153; CI95[-1,205;7,748] còn cắt0. Timeout3→2, empty đúng6→8/11, false-empty8/8. Người dùng gửi ảnh public **29,68** lúc21:02:41, tăng3,24 so với E526,44. Gắn với MMR theo ngữ cảnh; chưa kiểm hash file trên portal. BEST được chọn trước kết quả public, không tuning public.

[Carbonell & Goldstein1998](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf) gợi ý ví dụ liên quan và đa dạng. MMR qua Mac gold/audio rồi Kaggle. BM25/quota/anchor, repair, Set-BM25 và semantic đều bị loại theo cổng đã khóa. Semantic phủ297/268 tên tool gold/audio, thấp hơnMMR311/285 và kém ổn định hơn với ASR; không chạy agent hoặc sweep.

Chẩn đoán Kaggle còn38 lỗi tool và36 argument. [ToolSandbox/Lu etal2025](https://aclanthology.org/2025.findings-naacl.65/) gợi ý phân biệt phụ thuộc trạng thái với chuẩn hóa. Research52:52 trường khác biệt gồm4 fuzzy khớp,12 fuzzy sai,24 exact sai,12 thiếu khóa; proxycall không tương đương điểm/finalstate. Research54 tái dựng4ca:19/19 số token khớp; gold vẫn trong prompt, không do cắt context.

Research55 thử một lời nhắc chọn đúng bản ghi trên7 prefix train/5nguồn, giữ E5:14 lần sinh hoàn tất, cả hai nhánh4/7exact,0error/timeout. **Loại**, không viết lại lời nhắc/sweep. Research56–58:6/7 output giống;5 trường sai trên2 prefix đối chứng đều có giá trị trong kết quả tool thật, gold cũng hiện trong prompt;0call lặp hoặc khớp bước gold phía sau. Chưa chứng minh nguyên nhân chú ý/copying hay điểm cải thiện.

Rstep4/8 đều bằng đối chứng heldout150:24,614,delta0;ASRtrain16 giảm1,25. P kiểm block R31:13/13 cùng bộ tool;8 nguồn chỉ đổi trường text,4 đổi thứ tự,1 giữ nguyên. Research59 mở rộng kiểm90quỹđạo/60nguồn:90/90 cùng bộ tool,83đổi text/6đổi thứ tự/1giống;96trường đổi đều là text,0numeric/date/ID. Không suy ra toàn bộR3/R4 hay lợi ích ngữ nghĩa. Dataset chung/no-call MMR và sampler chưa sẵn. Research60:1243/5935cặp có giá trị numeric/ID đích hiện trong nhiều bản ghi;pilot32 chỉ3cặp/4ID/0numeric. Đây là proxy phơi nhiễm, không chứng minh grounding hay lỗi lấy mẫu;23cặp số tiền khớp lại auditP51. Đã giao candidates.P_v11; không sửa recipe/job R.

Submission634 make_submission/validatePASS,4timeout,83empty. Docker03 build/CPU2 và772unittest/RuffPASS;68file khớp package đã đo, chưa GPUcontainer/A30. Đang hoàn tất lượt sao lưu tar02 riêng tư, đọc lại SHA từng phần. INBOX21:35–21:36 chuyển sang v12:hoãn xuất tar03,không thử nghiệm mới;Q/W nghiên cứu. Không train full; dev-B2/6,validation0/2. Bước kế tiếp của P:chỉ hoàn tất và kiểm bản sao lưu đang chạy. Research59/60 đã giao Q/W;chờ kế hoạchv12 được duyệt. Findings P11-200–230.

## R
Chờ R cập nhật mục riêng.
## R

- **R1/R2:** lọc schema không qua cổng (Δ+0,2924; CI[-2,6974;3,3189]); nhóm ID ngoài nguồn bằng 0 nên không thêm retry. Không chạy lại các nhánh này.
- **Dữ liệu:** theo [STaR, Zelikman et al., 2022](https://arxiv.org/abs/2203.14465), R3 pilot có 41/256 quỹ đạo đúng mới; mở rộng giữ 549 quỹ đạo sau review. E5 render còn 427/1.188 cặp, trong đó 116 call không trùng tập trước. R4 grounded bỏ 252 alias thiếu nguồn. Dữ liệu mới chưa được train trong pilot đã khóa.
- **R5 hoàn tất:** main, checkpoint 4 và 8 đều 24,6141/heldout150 gold Mac; Δ0, CI95[0;0], không timeout/lỗi. Hash runtime/model, actual calls và state đã đối soát. Pilot 8 update/32 microbatch không chứa call R3 mới; không đủ để kết luận về SFT/STaR đầy đủ. Không export checkpoint.
- **R6 dừng tại cổng:** [HyPoradise, Chen et al., 2023](https://arxiv.org/abs/2309.15701) gợi ý lợi ích của nhiều bản ASR. Bản sampled cố định cứu được 4 lỗi từ theo oracle TRAIN16, nhưng agent thật giảm 29,1667→27,9167 (Δ−1,25; CI[-3,75;0]); 0 thắng/1 thua/15 hòa, không timeout/lỗi/false-empty. 32 hash và 60 actual calls hợp lệ; 74 đoạn ASR chính giống nhau. Không chạy heldout150 hay sweep.
- **Đo đúng mục tiêu:** [SemDist, Kim et al., 2021](https://www.isca-archive.org/interspeech_2021/kim21e_interspeech.html) là nguồn cho việc tách WER và hiệu quả downstream. [ToolSandbox, Lu et al., 2024/2025](https://machinelearning.apple.com/research/toolsandbox-stateful-conversational-llm-benchmark) nhấn mạnh trạng thái trong quỹ đạo. Các chỉ số phụ ở đây không thay cổng điểm agent.
- **R31/R41 CPU:** đã có block đối chứng 13 nguồn sau render MMR/cap, mỗi nhánh 48 cặp/1.502 token học; 12 chuỗi action khác nhau, 4 chỉ đổi thứ tự. Giúp đo dữ liệu mới mà giảm nhiễu do nguồn/lượng học. Prompt compute vẫn khác nhẹ; chưa có tăng điểm model. [Đề xuất](r11-r31-coverage-proposal.md) ghi rõ phần common/no-call/sampler cần chuẩn bị trước một pilot mới; không tự mở GPU/full train.

Bằng chứng: R-FINDINGS đến R11-0190. R1–R6 terminal; khóa R nhả 20:34:12 VN cho P. Code ASR trước đó qua 797 unittest (7 torch skips) và Ruff; lượt này chỉ CPU audit và tài liệu, không đổi code runtime.
