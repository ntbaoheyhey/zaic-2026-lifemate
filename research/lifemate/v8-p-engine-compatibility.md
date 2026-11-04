# P2 — Kiểm khả năng dùng engine, 04/11/2026

Đây là kiểm metadata/source, chưa chạy model và không phải bằng chứng tốc độ hay chất lượng.
Control cần Python 3.13, Torch 2.11.0+cu130, Transformers 5.13.0, Tokenizers 0.22.2,
NumPy 2.1.3, T4×2 và FP16. Không đổi môi trường của các notebook đang chạy.

| Engine | Bằng chứng | Quyết định hiện tại |
| --- | --- | --- |
| vLLM 0.33.0 | Wheel Linux có, nhưng ghim Torch 2.14.0 và Transformers ≥5.16.1. | Bỏ bản mới nhất vì khác runtime control. |
| vLLM 0.25.0 | Wheel cp38-abi3 Linux x86_64; Torch 2.11.0, Transformers ≥5.5.3; source có Qwen3.5 hybrid và nhánh Triton/FLA. | Có thể kiểm tiếp; chưa xác nhận cài đủ wheel, chạy FP16 trên T4, bộ nhớ và khởi động <90 giây. |
| SGLang 0.5.23 | Wheel cp313 Linux có, nhưng ghim Torch 2.14.1 và Transformers 5.19.0. | Bỏ bản mới nhất vì khác runtime control. |
| SGLang 0.5.11–0.5.17 | Torch 2.11.0 nhưng ghim Transformers 5.6.0, 5.8.1 hoặc 5.12.1. | Các bản đã kiểm không khớp Transformers 5.13.0. |
| SGLang 0.5.18 | Torch 2.13.0 và Transformers 5.12.1. | Không khớp runtime control. |

Không suy ra mọi phiên bản SGLang đều không hỗ trợ T4 từ kiểm tra này.
vLLM công bố hỗ trợ GPU compute capability ≥7.5, nhưng điều đó chưa chứng minh
toàn bộ đường Qwen3.5 hybrid FP16 chạy được trên T4. Source 0.25.0 chọn Triton/FLA
khi không đủ điều kiện GDN FlashInfer; các nhánh FlashInfer đó cần Hopper/Blackwell.
Dockerfile 0.25.0 ghim CUDA 13.0.2; tương thích nhị phân vẫn cần xác nhận trên Kaggle.

Wheel vLLM 0.25.0: SHA256
`c82e96b01af2142ef398ca92f1e9c5f4ffc119f2cc09fe68ea28865323532f0c`.
Probe tiếp theo chỉ dùng wheel, model/revision allowlist, offline khi inference,
giới hạn khởi động 90 giây, kiểm bộ nhớ với 2×T4 và ghi rõ không đo chất lượng.
Không build từ source hoặc nâng pip/runtime để ép cài. Probe02 đã claim acc8 và gửi private lúc17:06:53; quota29,72h, giới hạn GPU15phút, preflight4 PASS.

Backend hiện tại đã đặt `enable_thinking=False`; tối đa 256 token mỗi bước.
Soft24 cũ co giới hạn token và vẫn chạy full152 để lấy số. Bản ưu tiên27,5 dự báo bước kế theo thời gian thực đo, bỏ chi phí prefill lạnh đã cache khỏi ước lượng và giữ đủ256 token cho bước còn kịp. Watchdog30 gồm ASR giữ nguyên; không chọn hạn mềm nếu điểm giảm. Grader A30 nhanh hơn T4 theo người dùng, chưa có số đo A30.
Exact prefix cache giữ snapshot trước generation, dùng lại giữa các bước của một mẫu
và reset khi sang mẫu mới; chưa có thử nghiệm tái sử dụng giữa các mẫu.

Nguồn kiểm trực tiếp: [PyPI vLLM 0.25.0](https://pypi.org/pypi/vllm/0.25.0/json),
[PyPI SGLang](https://pypi.org/pypi/sglang/json),
[vLLM GPU](https://docs.vllm.ai/en/latest/getting_started/installation/gpu/),
[Qwen3.5 source 0.25.0](https://github.com/vllm-project/vllm/blob/v0.25.0/vllm/model_executor/models/qwen3_5.py),
[GDN source 0.25.0](https://github.com/vllm-project/vllm/blob/v0.25.0/vllm/model_executor/layers/mamba/gdn/qwen_gdn_linear_attn.py),
[Dockerfile 0.25.0](https://github.com/vllm-project/vllm/blob/v0.25.0/docker/Dockerfile).

Probe tái lập ở `scripts/prepare_engine_probe.py` và `scripts/cuda_engine_probe.py`: chỉ Kaggle, wheel-only, pin Python/runtime/model theo control, xác minh SHA256 và tensor, FP16/2T4, prefix cache và CUDA graph. Ngắt cả process group sau90giây; model chỉ ở thư mục tạm Kaggle. Hai test gồm kill cả tiến trình con và chặn model trên Mac; full610unittest có data BTC và Ruff422file PASS. Chưa có kết quả GPU cho probe.

Probe01 lỗi metadata trước khi chạy model, không chứng minh khả năng engine. Probe02 sửa kernelspec Python3 bằng snapshot mới; full615unittest có data BTC và Ruff422file PASS trước commit880b579. Không sửa notebook01 hoặc hai job hạn mềm đang chạy.
