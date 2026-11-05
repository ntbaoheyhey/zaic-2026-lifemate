# Research v11 — 05/11/2026

## P
Main E5 đã thành BEST: Kaggle 27,405 so với 22,730; CI95 [−0,27;10,18], timeout 10→3, empty đúng 3→6/11. Pipeline-02/634 và Docker CPU/tar PASS; chưa đo A30/GPU container.

P2 BM25 trên main tăng gold +5,981 và audio +5,336 điểm, nhưng audio false-empty 8→12 nên bị loại. Quota và anchor đã khóa; train-heldout150 không đủ bằng chứng cho ngoại lệ confident-empty nên tắt. Quota gold38,634vs31,469, Δ+7,165; CI[1,184;13,311], false-empty9vs7: qua gold. Quota audio28,870vs23,863, Δ+5,007; CI[−0,808;10,895], false-empty10vs8: bị loại bởi CIlo≤−0,5. Rpart3 đang chạy; anchor chờ sau đó.

Nguồn [Rubin2022](https://aclanthology.org/2022.naacl-main.191/), [Min2022](https://aclanthology.org/2022.emnlp-main.759/) và [Zhao2021](https://proceedings.mlr.press/v139/zhao21c.html) gợi ý kiểm demo/bias, chưa chứng minh nguyên nhân EOS. Audit main BM25 audio:11/12 false-empty dừng ngay;1 lỗi enum rồi dừng. Frozen repair sửa0; copy argument chỉ2/35wrongarg gold. R1 lọc schema gold+0,292<1 nên không audio.

CPU heldout: char4, request-only và MMR thuần bị loại theo cổng khóa. [MMR1998](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf)+quota tăng coverage gold302→311/421, cachedASR272→285/416, empty81/94→69/76. Tuy nhiên so với quota vẫn thêm34/35 tên tool ngoài mục tiêu; chưa có điểm agent. CLI tái hiện299case, thử sau P2/P3/P4.

[Lu2022](https://aclanthology.org/2022.acl-long.556/) hỗ trợ kiểm thứ tự demo, không kết luận đảo tốt hơn. Wrapper đảo thứ tự giữ nguyên selection/truncation/token trên299case; CLI152/source19 PASS. Scorer nhãn riêng, duplicate/terminal guard: goldregression và741tests/Ruff PASS. Thử agent sau MMR, chưa có lợi ích chất lượng.

[Hugging Face, truy cập2026](https://huggingface.co/docs/transformers/main/chat_templating) nêu rủi ro token đặc biệt bị lặp. Audit16 không thấy lỗi:2450 completion khớp offset/count của loader train đã đóng băng;803 prompt gold bước0 khớp byte và token với deploy. Điều này loại hướng lỗi cấu trúc đã kiểm, chưa loại learned stopping hay sai số recurrent.

Audit17 trên quota gold: frozenrepair không chạm35wrongarg hoặc9false-empty (8EOS ngay,1enum rồiEOS). Không đổi rules; replay không thay liveP4.

Audit18: 133/152 prompt quota/BM25 giống hệt tái hiện toàn bộ output; 19 prompt đổi demo giải thích trọn +1,184 điểm quota so BM25. False-empty còn8 trên nhóm không đổi; chưa suy ra audio.

Anchor CPU heldout: coverage307/286, empty63/73, nhưng thêm176/160 tên tool ngoài mục tiêu so BM25; 299query giữ anchor đúng. Chưa biết điểm agent; không đổi kế hoạch.

Audit20 phục hồi đúng hash source watchdog T4:3timeout giữ actualcalls/hash nhưng không có thời gian từng khâu. Chỉ cứu3mẫu thì trần tăng1,974đ/152; chưa biết gain thực. [PyTorch](https://docs.pytorch.org/docs/2.15/notes/cuda.html) nhắc CUDA bất đồng bộ cần đồng bộ khi đo; không suy timing từ Mac.

P3 portable:598case quota/anchor khớp demo, prompt và tokenID giữa hai tokenizer gốc trong hostCPU. Pinned Docker598case cũng PASS prompt/selection/count; tokenID giữa hai artifact khớp trong từng runtime, chưa lưu vector xuyên runtime. Không suy chất lượng CUDA.

Audit21 audio: ASR giống,131prompt giống cho output giống;21prompt đổi giải thích −0,329đ so BM25. Sửa2false-empty nhưng2mẫu khác mất điểm nhiều hơn. Giữ nguyên cổng.

Audit22 mọi615parsed proposals:repair chỉchạm1gold/2audio, đềucontacts.search đổihoa/thường. Trần cải thiện có điều kiện0,658/0,877đ nếu cácmẫu khácgiữnguyên;khôngphải livegain, P4vẫnchờ.

Bước tiếp: anchor gold→audio nếu đạt→Kaggle theo guard. CPU2 runtime PASS2input×4arm/8ToolEnv/8actualcalls nhưng dùng stub; phải preflight4/CPU2 lại trên payload cuối. Giữ BEST theo số Kaggle.

## R
Chờ R cập nhật mục riêng.
