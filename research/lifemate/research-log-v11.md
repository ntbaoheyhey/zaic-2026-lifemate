# Research v11 — 05/11/2026

## P
BEST đã đổi sang MMR trên Kaggle T4: **30,558 vs27,405**, tăng3,153; CI95[-1,205;7,748] vẫn cắt0. Timeout3→2, empty đúng6→8/11, false-empty8/8. Hai bản BEST đồng bộ. Pipeline02 có public26,44 và634 dòng hợp lệ; Docker build/CPU/tar PASS, chưa GPUcontainer/A30. Pipeline03 MMR đã chạy xong317+317; submission634 make_submission/validate PASS,4timeout,83empty. Người dùng đã báo ảnh public **29,68** lúc21:02:41, tăng3,24 so với E526,44; gắn MMR theo ngữ cảnh, không kiểm hash trên portal. Không dùng public chọn cấu hình.

[Carbonell & Goldstein1998](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf) gợi ý chọn ví dụ liên quan và đa dạng. MMR qua gold/audio Mac rồi Kaggle; các biến thể BM25/quota/anchor không qua cổng audio, repair không qua gold. Không đổi ngưỡng theo dev-A. Public CPU2/preflight4 và772 unittest/Ruff PASS; giả lập CPU chỉ kiểm tích hợp.

Research44–46 trên Kaggle: còn38 lỗi tool và36 argument. Trong37 mẫu sai tool có trace (1timeout thiếu trace),23/51 tên tool bị bỏ sót đã có trong demo;28 chưa có gồm3 vắng bank,7 không đủ điều kiện và18 mất ở bước chọn cuối. Train-heldout cũng mất78gold/90audio ở bước cuối. Đây là mô tả, không phải điểm có thể lấy lại.

[Gupta, Gardner & Singh2023](https://aclanthology.org/2023.findings-emnlp.930/) gợi ý chọn tập demo theo độ phủ. Research48 thử duy nhất Set-BM25 trong cùng pool MMR và2048token, tái lập299 đối chứng heldout: phủ thêm14 tên tool mỗi chế độ nhưng thừa+180gold/+100audio và selection đổi113→140. **Loại CPU**, không thử model hoặc dò cấu hình tiếp. Semantic117,65M theo [Wang2024](https://arxiv.org/abs/2402.05672) đã chạy Research49 với candidate33 cố định, tái lập299 đối chứng mỗi arm. Phủ297gold/268audio so vớiMMR311/285;selectionđổi128 so với113. **Loại CPU**, không thử agent/sweep; trọng số bị loại đã xóa, giữ mã băm và nguồn khôi phục.

[SUTime/Chang & Manning2012](https://aclanthology.org/L12-1122/) hướng dẫn tách biểu thức thời gian và mốc tham chiếu. Research40–43 Mac:9timestamp sai thời điểm;3nguồn đổi cue qua ASR. Trainmix phủ173/221 nguồn temporal; pilot32 có6 cặp temporal. Chỉ là độ phủ dữ liệu, không chứng minh đã học hay đủ fine-tune; giữ recipe/seed R đã khóa.

[Lu etal2025/ToolSandbox](https://aclanthology.org/2025.findings-naacl.65/) gợi ý phân biệt phụ thuộc trạng thái và chuẩn hóa. Research50 trên36mẫu sai argument Kaggle ghi52trường khác nhau/34nguồn:30text,16ISO,3số và3loại khác;3ghép call mơ hồ bị loại. Trong8timestamp đủ offset đều khác thời điểm;7trường thiếu/khôngparse,1date-only.3số gold đã có trong kết quả tool trước đó. Research52 xác nhận52trường=4fuzzykhớp/12fuzzysai/24exactsai/12thiếukhóa theo proxy nội bộ; proxycall tương đương không bảo đảm finalstate hoặc điểm BTC. Research54 tái dựng4ca có gold trong readresult:19/19 lượt khớp số token Kaggle, cả4 giữ gold trong prompt, dư≥7598token. Loại khả năng cắt mất giá trị do giới hạn context cho4ca này; chưa xác định nguyên nhân chú ý/liên kết. Không tự sửa theo dev-A. Research51:trainmix có23cặp liên kết loại hóa đơn→số tiền từ5nguồn, pilot32 chưa gặp cặp nào; chưa chứng minh cải thiện khi train.

Bước tiếp:634 đã validated; Docker03 build/CPU2PASS, sao lưu tar02 theo137phần≤96MiB qua Driveprivate với đọc lại SHA. Rstep4/8 đều bằng control150 train-heldout24,614,delta0; không checkpoint đạt. RASR16 giảm1,25,loại. Research55 thử một lời nhắc liên kết đúng bản ghi trên7prefix train/5nguồn:CPUpreflight61tokenPASS,14lượt nextcall hoàn tất:4/7exact mỗiarm,0regression/error/timeout. **Loại theo cổng≥2call thêm**,khôngviếtlạinhắc/sweep; đây không phải điểm agent/MMR. Không train full; dev-B2/6,validation0/2 không đổi. Docker/A30 phải kiểm riêng.

Research57 kiểm độc lập block R31:13/13 cùng bộ tool;8 nguồn đổi một trường text,4 chỉ đổi thứ tự,1 giữ nguyên. Input/hash khớp; không có thêm bài toán numeric/ID binding. Đây là dữ liệu thử đa dạng diễn đạt/thứ tự, chưa phải bằng chứng phủ thêm tool; đã ghi review vào P_v11 trong candidates. Chưa đủ dataset chung/no-call/sampler hoặc điểm agent để P xác nhận.

Research58 trên prefix train của55:0 call lặp hoặc trùng bước gold phía sau;5 trường sai của2 prefix đều có giá trị trong kết quả tool thật và gold vẫn hiện trong prompt. Giá trị hợp lệ/chưa bị cắt không bảo đảm chọn đúng bản ghi; chưa chứng minh nguyên nhân chú ý/copying. Đã ghi chẩn đoán cho R;không sửa recipe/BEST.

## R
Chờ R cập nhật mục riêng.
