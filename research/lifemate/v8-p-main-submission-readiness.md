# Main fine-tuned → đánh giá → submission

Người dùng yêu cầu dùng main đã fine-tune cùng ASR2 để tạo đủ634 dự đoán trên Kaggle. Main đã hoàn tất307/307; checkpoint200 do R chọn bằng heldout của train. Chưa có ứng viên ready trong candidates.json tại17:49 ngày04/11/2026; P chưa tạo job model main hoặc submission mới.

P đã bổ sung đường nhận export FP16 từ kernel private, không tải weights main về Mac. `cuda_llm_handoff.py` ràng buộc base/revision, checkpoint, hash training/export, từng file, license và giới hạn tensor. `stage_kaggle_llm.py` kiểm bytes rồi liên kết/copy model trong Kaggle; không thay checkpoint của R. Materializer giữ cả main đã gộp và ASR2, không tải lại base LLM. Reporter kiểm riêng model mới trước khi so với control.

`prepare_merged_llm_audio.py` tạo notebook mới từ control `v7-c-asr2-a152-01`: giữ nguồn inference, ASR2, prompt/few-shot, runtime, watchdog30 và tập input. Bản mặc định smoke20; sau khi smoke đạt mới chuẩn bị full152 cùng cấu hình. Hiện chỉ nhận cấu hình prompt giống control; nếu R giao needs khác phải triển khai và kiểm riêng, không âm thầm bỏ qua.

CLI nhận control, metadata nhẹ gồm run.json/download-manifest.json, snapshot ứng viên riêng, output mới, job ID, nguồn kernel main, JSON nguồn ASR và đường dẫn ASR dùng cho preflight. Snapshot ứng viên không thay hai BEST. Mọi push vẫn cần quota thực, source-access, khóa claim và kiểm trùng. Script chỉ chuẩn bị, không upload hoặc push.

Đã kiểm622 unittest với data BTC và Ruff428file. Notebook chuẩn bị đã PASS cả4 bố cục mount với control thật, nguồn ASR hiện có và metadata main tổng hợp. Đây chỉ là kiểm cấu trúc: không tải/chạy main, không chứng minh chất lượng hoặc latency.

Phát hiện tích hợp cần R xử lý trước handoff: wrapper `kaggle_llm_export.py` thêm runtime vào run.json sau khi exporter đã ghi download-manifest.json.conversion. Hai record phải đồng nhất khi giao export. P đã ghi vào `submission_requests[].P_integration_findings`; không sửa source hoặc snapshot job R.

Kế tiếp: nhận export ready và needs từ R; kiểm metadata/tensor/license/hashes; preflight với metadata thật; smoke20 rồi full152 trên Kaggle, chấm và so cặp local. Sau đó đóng băng đúng main+ASR2 cho smoke5 và public634, chạy make_submission/validate. Báo chất lượng và timeout gate đúng kết quả; không tự nâng BEST, không nộp portal, không dùng public để tuning.

Đã nối đường tạo public cho main dù main chưa được chọn làm BEST. `prepare_kaggle_submission.py --candidate-snapshot` chỉ nhận snapshot trùng bản đã đo và có trial authorization; giữ nguyên báo cáo gate cùng hai BEST. Notebook public giữ nguồn kernel private của main/ASR2, khôi phục đúng ASR theo hash và stage main trên Kaggle trước materialization. Template sau staging phải khớp hash đã đo; smoke5 vẫn kiểm source/model/runtime giống bản đánh giá. Không tải weights main về Mac.

Kiểm tra mới:624 unittest với data BTC, Ruff429file PASS. Test tích hợp tạo đủ634 input giả lập, nguồn main/ASR giả lập và cả4 bố cục mount; kiểm BEST không đổi, gate FAIL không bị ghi thành PASS, và ứng viên sai snapshot/thiếu authorization bị từ chối. Đây là kiểm công cụ; chưa chạy model main hoặc sinh634 prediction thật.

CI GitHub ở commit c5af999 báo27 lỗi môi trường: thiếu đường dẫn scripts và thiếu mlx/mlx_lm cho các test tensor/optimizer/checkpoint CPU. Workflow bổ sung PYTHONPATH=src:scripts và cài mlx[cpu]/mlx-lm[cpu]0.32.2, có wheel Linux được xác minh trên PyPI. Giữ nguyên test; không tải hoặc chạy checkpoint thật. Local624test với data BTC PASS; chế độ không có data BTC cũng PASS, skip2test cần dữ liệu. Kết quả Linux CI mới phải được kiểm riêng sau push.

CI Linux37417c4 cài dependency thành công, chỉ còn1lỗi do test_b2_requires_completed_b_measurement tạo TemporaryDirectory trong outputs chưa tồn tại ở checkout sạch. Test nay tự tạo thư mục outputs, giữ nguyên các kiểm tra provenance;8test của module PASS từ cwd trống.

CI Linux650a457 đã PASS trên GitHub Actions (run690); local full624test có data BTC và Ruff433file PASS. Bản sửa test còn được chạy từ cwd trống,8test PASS.
