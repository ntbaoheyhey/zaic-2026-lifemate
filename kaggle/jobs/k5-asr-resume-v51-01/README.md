# K5 — resume sau smoke 5 update, acc5

1. Source trainer, manifest train, config và checkpoint phải trùng smoke5; không chạy lại 5 update đầu.
2. CPU preflight đủ bốn bố cục; toàn bộ file có manifest/hash, không load model trên Mac.
3. Version dataset private k5-asr-s5-v51-01; giữ version cũ và không public.
4. Push notebook mới trên acc5 khi slot trống; timeout tối đa 3 giờ, quota còn ít nhất 3 giờ.
5. Tải base ASR đúng pin và port tensor như smoke; inference mạng bị tắt trong training.
6. Resume checkpoint-5 gồm adapter, optimizer, scheduler, scaler và RNG; một epoch trên 3166 train gốc.
7. Eval/checkpoint mỗi 50 update trên 350 audio heldout train; early stop sau ba lần không giảm.
8. Kết quả chỉ là ứng viên ASR, còn cần CER/recall và audio agent CUDA trước giữ adapter.
9. Sharing đang tạm bỏ qua theo người dùng; giữ private, không điều khiển trình duyệt.
