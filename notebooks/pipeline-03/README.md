# Pipeline-03 — main MMR + ASR2

MMR là BEST sau so cặp Kaggle dev-A152:30,557644 vs E527,404971, tăng3,152673; CI95[-1,205253;7,747598]. Timeout3→2;emptyđúng6→8/11;falseempty8/8. CI vẫn cắt0. Không suy điểm public hoặc latencyA30.

Hai notebook private part0/part1 chạy317+317mẫu, giữ nguyên checkpoint200/ASR2, demoMMRquota lambda0.7 và watchdog30. Cả hai CPU2/preflight4/sourceaccess/private check PASS trước push. Cả hai COMPLETE; submission634 đã ghép và make_submission/validate PASS,4timeout,83empty. File `outputs/submissions/pipeline-03-mmr-01/submission.jsonl`, SHA256 `3e0196b655efa45d90429da359eba252761b72ea3af37d46e85a040932527646`. Người dùng gửi ảnh kết quả lúc21:02:41 ngày05/11: public **29,68**, tăng3,24 so với E526,44. Gắn với bản MMR theo ngữ cảnh trao đổi; ảnh không chứa hash file đã upload. Bằng chứng: outputs/v11-p/public-mmr-user-score-01.json. BEST đã chọn trước kết quả public; không tuning theo public.

Lệnh đã dùng để ghép output thực (không chạy lại trên đầu ra hiện có):

```sh
PYTHONPATH=src:scripts .venv-full/bin/python scripts/collect_retrieval_public.py \
  --root "$LIFEMATE_DATA_ROOT" \
  --job outputs/kaggle/v11-p-mmr-public-p0-01 \
  --job outputs/kaggle/v11-p-mmr-public-p1-01 \
  --gate-job outputs/kaggle/v11-p-retrieval-a152-01 \
  --score outputs/kaggle/v11-p-retrieval-a152-01/score-01.json \
  --arm main-mmr-quota \
  --output outputs/submissions/pipeline-03-mmr-01
```

Collector kiểm terminalreceipt, nguyênvẹn634ID, đúng thứtự, model/source/runtime/policy, actualcalls và hash; không điền thiếu/chạy lại/chọn lại public. Chỉ tạo file khi make_submission/validatePASS.

Người dùng tự nộp và thêm group **Zalo AI Challenge 2026** vào notebook/dataset. Docker03 đã build/CPU2structuralPASS,772postcleanupunittestPASS;gói khớp68file đã đo. Chưa xuất tar03,đang sao lưu tar02 theo giới hạnđĩa. Package dùng auto dtype(FP16 trênT4);chưaGPUcontainer/A30.
