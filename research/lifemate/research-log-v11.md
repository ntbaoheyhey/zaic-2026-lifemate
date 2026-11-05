# Research v11 — 05/11/2026

## R

- **Ưu tiên tool/argument.** R1lọcschema khôngđạt:Δ+0,2924,CI[-2,6974;3,3189]. R2 khôngcó actualIDngoàinguồn,17/38fieldcopyable;khôngmở retry. [ToolLLM,Qin et al.,2023](https://arxiv.org/abs/2307.16789).
- **R3 dữ liệu:** [STaR,Zelikman et al.,2022](https://arxiv.org/abs/2203.14465) pilot64×4 có41/256lượtđúngmới,cứu13/44greedyfail. Mởrộng3636rollout/909nguồn:562unique,reviewgiữ549. E5render427quỹđạo/1188pair/34empty,exactruntimeSHAđãkiểm. Đây là dữliệu,chưa tăngđiểmmodel.
- **Chấtlượng nhãn:** R4loại252aliasthiếunguồn;groundedE5giữ1177quỹđạo/3648pair,0mâuthuẫntarget. R32theo [ToolSandbox,Lu et al.,2024/2025](https://machinelearning.apple.com/research/toolsandbox-stateful-conversational-llm-benchmark):562quỹđạo có16emptyread nhưng15hợplệ;soobservationgold chỉflag1/13semanticreject. Chỉreviewtriage,không blanketreject.
- **R33 novelty:** expanded1188pair có964trùngprior,90calltargetkhác/ngữcảnhcũ,26call/ngữcảnhmới,108terminal/ngữcảnhmới.116nonduplicatecallpairs/60nguồn/31tools;0EOSconflict. Táchriêng,chưatrain. Pilotcũ32micro có0novelR3calltarget,nên khôngsuy tácdụngriêngSTaR.
- **Runtime:** Macbackward khôngđạt128token lossrelative0,0018844>0,001;dừng. [Apple MLX0.32.4](https://raw.githubusercontent.com/ml-explore/mlx/v0.32.4/mlx/fast.cpp) đổiSDPA khi gradienttracing. CUDAprobe4mốc32/128/2743/8068đạt;pilot8updates/32microđãxong,frozenhashkhôngđổi,exportstep4/8MLX. [LoRA,Hu et al.,2021](https://arxiv.org/abs/2106.09685) matrixportabilityđạtCPU;khôngsuy điểmCUDA từMac.
- **R5 đangchấm:** controlheldout150=24,6141 Macgold,0timeout/error. Resume32đầunạpnhầmmaineditableđãloại;32mới+118cũ khớp19sourcehash/cấu hình/actualcalls/hash. Step4 đã đủ150:24,6141,Δ0,CI[0,0],khôngđạt;step8kếtiếp;giữE5/watchdog30;pairedCIlo>0mớigiaoP. Khôngchọnloss/khôngtrainfull/BEST/submission.
- **R6/ASR:** R30gold/audiogap7,606đ khôngphảingưỡngcóthểthu hồi;25mẫutăng nhưng10mẫugiảm. Context200đãthuaMacagentΔ-1,774. R34installedMLXAPI khôngcónbest/count,kwargsbịbỏ;[Qwenofficial](https://github.com/QwenLM/Qwen3-ASR/blob/main/qwen_asr/inference/qwen3_asr.py) cũngchỉlấyoutputđầu. Đềxuất sampled-alternative riêngsauR5,phảikiểmCPUvà live30s trênTRAIN,trướcKaggle.

- **R35/R36:** pilot chỉ phơi nhiễm108/443heldoutgoldcalls;48/121mẫuaction chưađạt có0tooltargettrongpilot,khôngsuycausal. Theo [HyPoradise,Chen et al.,2023](https://arxiv.org/abs/2309.15701), chuẩn bị sampledASRpair TRAIN16 (0/0,7;seed2026),táchsource/audio,khôngmodelngoài. Bộtest790/Ruff558đạt;chờR5 rồi đo diversity/oracleWER trướcagent,khôngdùngoraclechọntext khiinference.

- **R37:** Bước 4 đổi chuỗi call ở 2/150 mẫu nhưng không đổi điểm. Cả hai adapter có cập nhật khác 0 ở 7 module; 14 tensor khác nhau giữa bước 4 và 8. Kiểm source stock loader và test CPU không thay thế đo logits trên model thật. Hoàn tất bước 8 trước khi kết luận; không tăng số bước hoặc đổi recipe. [MLX-LM loader, Apple](https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/tuner/utils.py).

R-FINDINGS đếnR11-0175;R-NOW giữjob/PID/deadline/lệnhtiếp. Bước kếtiếp: hoàn tất hai checkpoint trên150mẫucốđịnh,khôngđổirecipe/seed/ngânsách.
