# K5 — đánh giá ASR CUDA, train-heldout

1. Input chỉ ID/audio, cùng 108 nguồn đã khoá; gold và label chỉ dùng scorer local.
2. CPU preflight bốn bố cục trước push; smoke riêng hai nguồn tối đa 15 phút.
3. Tải ASR HF đúng revision, kiểm hash và port giữ nguyên tensor; không load model trên Mac.
4. Base/candidate dùng cùng GPU, dtype, versions, source; candidate chỉ thêm adapter đã train xong.
5. Mỗi sample nhận đủ audio lịch sử và hiện tại; không cache ASR giữa các sample.
6. Tải output, chạy asr_cuda_eval.py score trên host rồi so CER/WER/recall tên-số và P95.
7. Candidate giữ khi CER giảm, recall tên tăng, P95 tăng tối đa một giây; còn phải qua agent audio.
8. Giữ dataset/notebook private. Người dùng đã bỏ qua sharing; không dùng trình duyệt.
