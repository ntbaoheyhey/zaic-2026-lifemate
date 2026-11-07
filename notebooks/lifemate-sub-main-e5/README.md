# lifemate-sub-main-e5

Submission theo yêu cầu trực tiếp của người dùng: main checkpoint000200 đã gộp FP16 cùng ASR2 checkpoint792, C1+L3+E5(2048)+L5, watchdog30. Cấu hình chưa được đánh giá dev-A Kaggle tại lúc chuẩn bị; kết quả dev-A do P báo. Không phải BEST, không bật hạn mềm hoặc FLA conv.

Dùng `scripts/prepare_sub_main_e5.py` từ source đóng băng của `notebooks/pipeline-01/`. Preparer chỉ thay LLM và thêm kiểm nguồn/staging, public-only input, chia3phần và giới hạn12600giây. Giữ byte-identical mã inference, ASR2, prompt/few-shot và runtime của pipeline-01. Hash main, manifest, license Apache-2.0 và ngân sách tensor được kiểm trước inference trên Kaggle; không tải9GB weights về Mac.

Smoke gồm5mẫu đầu public. Chỉ chạy3notebook phần sau khi smoke đủ5dòng,0lỗi,make_submission/validate PASS. Ba phần giữ thứ tự634ID gốc:211/211/212; mỗi phần một tài khoản T4×2 FP16, GPU0 dùng inference như pipeline-01. Mỗi tài khoản được claim bằng khóa mkdir trước push, quota còn ít nhất6.5giờ và không có job khác chạy.

CPU2 chạy trong Docker runtime có57pip pins của pipeline-01, không model/ToolEnv/prediction. Notebook được kiểm cả4bố cục mount bằng `scripts/kaggle_preflight.py`. CPU preparation chỉ dùng input public, audio và môi trường ban đầu opaque; không đưa label, final_state, dev-B hay validation vào dataset.

`collect_sub_main_e5.py` kiểm đủ634ID, provenance/source/model/runtime và actual calls trước khi ghép; không điền mẫu thiếu, không replay ToolEnv. File cuối nằm tại `outputs/submissions/sub-main-e5-01/submission.jsonl`, kèm `summary.json` và kết quả make_submission/validate. Public chỉ dùng tạo file, không dùng tuning.

Notebook/dataset mới đều private. Người dùng thêm group **Zalo AI Challenge 2026** quyền xem và tự upload file submission; S không nộp portal hoặc Drive.

Kết quả 04/11/2026: cả ba phần COMPLETE và provenance PASS; file ghép đủ634ID,9timeout,85mẫu0call,0điền bổ sung,make_submission và validate PASS. Quota ba phần3.51GPUh; gồm smoke3.85GPUh. Tổng tensor đo được5.321.691.648 (<6B); LLM4.539.265.536. SHA-256 submission: `62d7b56f591092017f539817ee422a9481238fc71038ac9284593bf3d7a5ce29`. Mọi claim S đãdone; request user-main-ft-submission-01 đãdone-by-S. Điểm dev-A do P báo riêng; người dùng tự upload.
