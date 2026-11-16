# K5 — ASR LoRA trên dữ liệu train gốc, acc5

1. Tạo dataset private từ upload-files.txt; owner chỉ điền trong metadata local.
2. Push notebook private với T4; tên notebook/dataset dưới 50 ký tự.
3. Checkpoint tải từ đúng pin configs/models.json, kiểm hash và port tensor byte-preserving trên Kaggle.
4. Chỉ 972 nguồn/3166 audio train và 108 nguồn/350 audio heldout, không dữ liệu dev hoặc validation.
5. Native Transformers 5.13.0; LoRA rank 8 trên decoder, audio encoder đóng băng; một epoch, LR 1e-4.
6. Loss chỉ transcript/EOS; prompt, audio và padding được mask; năm mươi update đầu ghi thời gian và bộ nhớ.
7. Eval/checkpoint mỗi 50 update, early stop sau ba lần không giảm; resume cần cùng provenance và đủ optimizer/RNG.
8. Tải results về outputs/kaggle/k5-asr-lora-v5-01/results; adapter và merged ASR chỉ là ứng viên, cần CER/recall và gate audio.
9. Chia sẻ dataset/notebook vào nhóm Zalo AI Challenge 2026 trên UI khi người dùng cho phép; không public.
10. Không inference/train trên Mac, không portal; giữ output cũ và một journal row cho lượt Kaggle.

Bản chuẩn bị lịch sử chưa push GPU; v5.1 dùng k5-asr-s5-v51-01 với CPU preflight và smoke riêng. Không gửi bản này.
