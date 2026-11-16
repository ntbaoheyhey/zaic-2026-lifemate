# K1 — hai backend trên cùng GPU, audio dev-A

1. Dùng acc1 và quota miễn phí; dataset, notebook và output đều private.
2. Upload đúng thư mục trong upload-files.txt; archive không chứa weights, gold transcript dev, nhãn hoặc final_state.
3. Điền owner chỉ trong metadata local ngoài git; push kernel riêng bằng accelerator NvidiaTeslaT4.
4. Notebook tải đúng HF revision, kiểm Git blob/SHA256, chuyển ASR lossless và đóng dấu package trước khi chạy offline.
5. B0 dùng Transformers/Torch không kernel tùy chọn; B1 chỉ thêm flash-linear-attention 0.6.0 và causal-conv1d 1.7.0, cùng GPU/dtype/versions và 20 ID đầu dev-A.
6. Mọi bước giải mã LLM/ASR kiểm NaN/overflow. Nếu năm mẫu đầu có execution error, giữ output và dừng trước mẫu tiếp theo. Không retry để chọn kết quả.
7. Watchdog cứng 30 giây giữ mọi actual call. Model load/reload ghi riêng; không tính vào latency mẫu.
8. Tải b0/b1 JSONL, run, traces, summary, watchdog, requirements và log về results; chỉ chấm local bằng nhãn.
9. Chỉ theo dõi kernel cách ít nhất 10 phút. Không coi 20 mẫu là quality gate 152 mẫu, không suy tốc độ A30 từ T4.

Gold bị giữ local theo mục 1.2; đây là phép so backend bằng audio, chưa hoàn thành phép đo gold mà K1 ban đầu yêu cầu.
