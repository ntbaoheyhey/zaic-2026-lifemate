# LifeMate — Prompt v5.1, Phiên 1 (Kaggle/CUDA): tiếp tục, sửa cách chạy cho chắc

> Soạn ngày 03/11/2026 lúc khoảng 19:20 VN, từ nhánh `codex/lifemate-cuda` (commit `cf7af3e`): `HANDOFF-cuda.md`, `experiments-cuda.jsonl` (5 dòng), `kaggle/ACCOUNTS.md`, `kaggle/jobs/*`; và nhánh `codex/lifemate-autopilot` (commit `d12ee23`): `BEST.json`, `HANDOFF.md`. Người soạn không chạy model. Kiểm lại mọi số trong repo trước khi dựa vào.

---

## 0. Đây là gì

Bạn là **Phiên 1** (Kaggle/CUDA), làm trong worktree `.worktrees/cuda`, nhánh `codex/lifemate-cuda`. Prompt này **nối tiếp** `research/lifemate/codex-mega-prompt-v5-phien1.md` (đã có trong repo). Mọi luật, task K0–K9, quy tắc HANDOFF và commit của v5 vẫn giữ nguyên. **Chỗ nào prompt này nói khác thì theo prompt này.**

Việc đầu tiên:
1. Lưu prompt này vào `research/lifemate/codex-mega-prompt-v5.1-phien1.md`, thêm một dòng vào `AGENTS.md` (mục Phiên 1) rằng v5.1 ghi đè v5 ở các điểm nêu dưới đây.
2. Đọc `HANDOFF-cuda.md`, `outputs/cuda-state.json`, kiểm trạng thái ba job bản 03 (`kernels status`). Không push lại job đang chạy hay đã chạy xong.
3. Tiếp tục làm, không dừng để hỏi.

---

## 1. Hiện trạng (lúc soạn)

| Việc | Trạng thái |
|---|---|
| K0 | Xong: CLI 2.2.5 trong `~/.kaggle-venv`, 5/5 tài khoản dùng được, draft PR #8 |
| K1 backend (acc1) | Bản 01 và 02 lỗi trước khi load model (đường dẫn input: Kaggle tự giải nén `bundle.tar.gz`). Bản 03 đã gửi 19:07 |
| K3 LoRA (acc2, acc3) | Bản 01 lỗi đường dẫn input. Bản 02 OOM trên một T4 (bf16 giả lập). Bản 03 dùng FP16 + chia layer qua 2 GPU, đã gửi 19:04 và 19:07 |
| K5 ASR (acc5) | Dữ liệu CPU xong (972 nguồn / 3.166 audio train, 108 nguồn / 350 audio heldout), trainer chính thức đã ghim; chưa chạy GPU |
| K2, K4, K6, K7, K8 | Chưa bắt đầu. Chưa có số CUDA nào |
| GPU đã dùng | acc1 khoảng 2,5/30 giờ, các tài khoản khác gần 0. Quota reset 07/11 07:00 VN |

Phiên 2 (Mac): BEST vẫn là C1+L3+E5 (gold 31,81, audio 14,44). A1 bf16 ASR bị bỏ ở agent audio (+1,47, CI cắt 0). Đang chạy M4 (L5).

**Bài học:** 5/5 lượt Kaggle đầu đều hỏng vì lỗi cấu hình (đường dẫn input, dtype, bộ nhớ), không phải vì model. Mỗi vòng sửa mất khoảng 30–60 phút. Phần 2 dưới đây nhằm chặn loại lỗi này trước khi push.

---

## 2. Thay đổi so với v5

### 2.1. Thứ tự ưu tiên mới

1. **K1 → K2 audio trên CUDA** (acc1, acc4): đây là việc quan trọng nhất, vì chưa có một số CUDA nào. Nếu bản 03 của K1 lỗi, sửa và chạy lại K1 trước mọi thứ khác.
2. **Một** job LoRA (acc2, LR 1e-4). Job LR 5e-5 (acc3) chỉ chạy tiếp **sau khi** job acc2 đã qua smoke 50 update. Nếu cả hai bản 03 đang chạy và smoke đều qua thì cứ để cả hai chạy.
3. K5 ASR LoRA (acc5), chạy song song khi acc5 rảnh.
4. K4 → K6 → K7 → K8 như v5.

### 2.2. Chặn lỗi trước khi push (bắt buộc)

1. Viết `scripts/kaggle_preflight.py` (có test): giả lập trên Mac CPU đúng bố cục thư mục input mà Kaggle tạo ra cho **cả hai** trường hợp: (a) file archive còn nguyên, (b) Kaggle đã tự giải nén thành thư mục, và cả trường hợp lồng thêm một cấp thư mục. Chạy toàn bộ phần khám phá input, đọc manifest, kiểm hash, dựng cấu hình của notebook tới **ngay trước** bước load trọng số. Không load model thật trên Mac.
2. Mọi notebook phải qua preflight trước khi push. Lỗi thì sửa local, không push để "thử xem".
3. Mỗi job mới hay mỗi lần sửa lớn: push trước một bản **smoke ngắn** (≤ 15 phút GPU: load model, 2 mẫu inference hoặc 5 bước train, in bộ nhớ đỉnh, kiểm số hữu hạn). Smoke qua mới push bản đầy đủ.
4. Notebook in ngay đầu (≤ 15 dòng): GPU và số GPU, compute capability, dtype được chọn, version Torch/Transformers/PEFT, cây thư mục input tới độ sâu 3 (chỉ tên, không nội dung).

### 2.3. Thang xử lý OOM cho LoRA trên T4 (16 GB, không có bf16 thật)

Mỗi bậc thử một lần, ghi kết quả, chỉ lên bậc sau khi bậc trước vẫn OOM hoặc loss không hữu hạn:
1. FP16 + chia layer qua 2×T4 + gradient checkpointing + LoRA giữ FP32 + GradScaler (bản 03).
2. Thêm: giảm cap độ dài từ 8.072 xuống 6.144 token, **bỏ nguyên ví dụ** dài hơn (không cắt target), ghi số ví dụ bị bỏ theo nguồn gold/ASR.
3. QLoRA: base 4-bit NF4 (bitsandbytes, version ghim), compute FP16. Adapter vẫn phải đánh giá trên base FP16/bf16 như lúc nộp (K4).
4. Chỉ áp LoRA cho attention (bỏ MLP), ghi số tham số adapter mới.

Nếu FP16 cho loss NaN/Inf: thử giữ các lớp norm và phần linear-attention ở FP32, ghi lại. Không giảm số layer train chỉ để chạy nhanh hơn.

### 2.4. Sửa luật dữ liệu dev-A

v5 viết "không đưa gold transcript của dev lên Kaggle" là quá chặt và đang chặn K2 gold. Sửa lại: **được** đưa transcript gold (`audio_text`) của **dev-A** lên dataset **private** để chạy chế độ gold trên CUDA (chỉ để đối chiếu với Mac). Vẫn **không** đưa nhãn, `final_state`, hay bất cứ thứ gì của dev-B và validation ngoài input + audio + environment như v5 cho phép. K2 gold chạy sau K2 audio, chỉ khi còn giờ GPU.

### 2.5. Vận hành

- Mỗi tài khoản tối đa một job GPU tại một thời điểm. Trước khi push, kiểm `outputs/cuda-state.json` và `kernels status` để không gửi trùng.
- Sau mỗi job, cập nhật giờ GPU đã dùng (`kaggle quota` nếu CLI có, không thì cộng thời gian chạy) cho từng tài khoản. Khi một tài khoản còn < 3 giờ, không gửi job train dài cho tài khoản đó.
- Theo dõi job bằng `kernels status` cách nhau ≥ 10 phút. Có thể giữ lịch theo dõi 15 phút hiện có; không tạo thêm lịch khác.
- **Chia sẻ vào group "Zalo AI Challenge 2026":** mọi dataset và notebook Codex tạo hoặc push lên Kaggle (kể cả bản smoke, bản sửa lỗi, bản version mới) đều phải được chia sẻ **private** với group Kaggle "Zalo AI Challenge 2026" của nhóm. Không bao giờ để public.
  - Trước mỗi lần push, kiểm `--help` của CLI đang dùng (`kernels push`, `datasets create`, `datasets version`) và metadata hiện hành xem có trường hay cờ nào để chia sẻ với group không. Có thì dùng và ghi cách dùng vào `kaggle/ACCOUNTS.md`.
  - Nếu CLI không hỗ trợ (HANDOFF trước ghi là CLI chưa có trường này cho notebook): sau mỗi lần push, ghi vào mục "Việc người dùng làm" của HANDOFF-cuda và trong chat một dòng cho từng notebook hoặc dataset mới: tài khoản, tên, link, và việc cần làm "mở Share, thêm group Zalo AI Challenge 2026 (quyền xem)". Không chờ người dùng làm xong mới chạy job, vì notebook vẫn chạy được khi chưa chia sẻ.
  - Không điều khiển trình duyệt (Safari hay trình duyệt khác) để tự chia sẻ.
  - Lưu danh sách notebook/dataset đã chia sẻ và chưa chia sẻ trong `outputs/cuda-state.json` (`group_sharing`). Nếu người dùng báo đã chia sẻ, cập nhật lại.
- Lỗi ở job Kaggle: đọc log (≤ 40 dòng cuối), ghi đúng một dòng journal, sửa, chạy preflight, rồi mới push lại. Cùng một lỗi 3 lần thì ghi blocker, chuyển sang job khác.

---

## 3. Bước tùy chọn cuối: train lại trên đủ dữ liệu

**Chỉ làm khi người dùng nhắn đúng cụm "train full" trong chat**, và chỉ sau khi K7 (validation) xong, cấu hình cuối đã chốt.

### K10. Adapter "full" cho bản nộp

1. Dùng **đúng** cấu hình cuối (controller, few-shot, renderer, hyperparameter của adapter đã qua K4 và K7). Không đổi gì khác.
2. Dữ liệu train: đủ 1.545 mẫu train gốc (train + dev-A + dev-B + validation). Few-shot bank vẫn chỉ từ partition train gốc như cũ, để giữ đúng cấu hình đã đo. Dữ liệu chỉ từ bộ train của BTC; không dùng public test.
3. Số epoch giữ như bản đã chọn (số bước tăng theo tỷ lệ dữ liệu). Không eval-loss early stopping vì không còn heldout; dùng đúng số bước tương ứng điểm dừng của bản đã chọn, quy đổi theo tỷ lệ.
4. Làm tương tự cho adapter ASR nếu K5 được giữ.
5. Không thể đo lại chất lượng sau bước này. Chỉ kiểm: chạy không lỗi, đúng định dạng, tổng tham số, latency trên 20 mẫu dev-A (chỉ để kiểm tốc độ, **không** dùng làm số chất lượng vì dev-A đã nằm trong dữ liệu train).
6. Build bundle riêng `final-full`, giữ nguyên bundle `final-dev` đã kiểm. Trong `docs/submission-checklist.md`, ghi rõ hai lựa chọn: `final-dev` (đã đo, an toàn) và `final-full` (thêm 30% dữ liệu, chưa đo được). Người dùng chọn bản nộp; mặc định khuyến nghị `final-dev` nếu người dùng không nói gì.

Nếu người dùng chưa nhắn "train full" khi các task khác đã xong, ghi một dòng trong mục "Việc người dùng làm" của HANDOFF-cuda rằng bước này đang chờ quyết định, rồi tiếp tục vòng lặp K9.
