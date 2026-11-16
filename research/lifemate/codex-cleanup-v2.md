# LifeMate — Codex dọn dung lượng Mac, lượt 2 (dọn thật, có sao lưu Google Drive)

> File này được giao cho **phiên P qua INBOX-P**, nên không cần dán tay. Trong repo nó nằm ở `research/lifemate/codex-cleanup-v2.md`. P làm việc này như một **việc chèn** ngay lượt kế tiếp. Job Kaggle đang chạy vẫn để chạy.
>
> **Khoá dọn:** trước khi bắt đầu, P tạo `outputs/handoff/disk-cleanup.lockdir` (bằng `mkdir`) và ghi `outputs/handoff/disk-cleanup.json` (`{"by":"P","started":"...","expected_end":"..."}`). Trong lúc khoá tồn tại, R không ghi gì > 1 GB, không xoá gì và không chạy job model trên Mac. Nếu R đang giữ `mac-model.lockdir` thì P đợi R nhả khoá, hoặc đợi tối đa 2 giờ. P không chạy job model trong lúc dọn. Dọn xong thì xoá khoá.

---

Bạn là Codex (phiên P, việc chèn). Việc của lượt này: **giải phóng nhiều dung lượng trên Mac**, để người dùng yên tâm treo máy chạy lâu, mà **không làm hỏng** những gì P và R cần để làm tiếp. Trong lúc dọn: không chạy model, không train, không push Kaggle, không sửa code. Không dùng helper/subagent. Sao lưu vào Drive của chính người dùng theo phần 3 là được phép, luật "không nộp Drive" chỉ áp dụng cho việc nộp BTC. Trả lời người dùng bằng tiếng Việt, chat ≤ 20 dòng.

**Mục tiêu:** trống ít nhất **450 GiB** (hiện có 341 GiB). Dừng khi đạt mục tiêu và đã dọn hết những mục an toàn trong phần 4.

## 0. Vì sao lượt 1 gần như không dọn được gì (đọc kỹ, không lặp lại)

Lượt 1 lúc 14:59 chỉ giải phóng 0,24 GB thực. Toàn bộ model và gói trong `zaic` bị giữ lại vì ba luật quá chặt:
1. Mọi đường dẫn **có nhắc tới** trong bất kỳ file state nào, **kể cả state lưu trữ** (`autopilot-state-archive-v4.json`), đều bị coi là PROTECTED. Lượt đó có 72.150 đường dẫn PROTECTED, nên gần như không còn gì để xoá.
2. Mọi thư mục có file sửa trong 6 giờ gần nhất bị giữ.
3. Tar Docker được giữ vì đang "chờ upload Drive".

Lượt này **thay ba luật đó** bằng các luật ở phần 2: chỉ bảo vệ thứ **đang dùng**, và thứ chỉ còn là lịch sử thì giữ lại provenance bằng tombstone cùng bản sao trên Drive hoặc Kaggle. Hồ sơ lượt 1 nằm ở `outputs/cleanup/2026-11-04/` (gồm `plan.tsv`, `run-1448/`). Đọc để dùng lại số đo và hash, không cần đo lại từ đầu.

## 1. Bối cảnh (báo cáo lúc 18:42 ngày 04/11)

| Vị trí | GiB | Ghi chú |
|---|---:|---|
| Docker (`Docker.raw`) | 133 | 8 image, 0 container. Docker báo image thu hồi được 60,6 GB, build cache 93,8 GB (thu hồi được 11,1 GB) |
| `zaic/outputs` | 120,6 | `release/` 43,7 (pipeline-01 24,4, hai gói `v7-c-*` mỗi gói 11,2), `kaggle/` 43,5, `deployment-c1l3*-v4-01` 2×10,5, `model-research/` 7,2, `*-convert-*` 3×1,5 |
| `zaic/models` | 38,3 | 15 thư mục |
| `sc203` | 37,7 | dự án khác: `.worktrees/sonicmaster-kaggle/.qa` 29,3 |
| `/private/tmp` | 13,9 | khoảng 11 bản clone tạm của taskbar-hero, mỗi bản có `node_modules` khoảng 950 MB |
| `~/.codex` | 15,2 | worktrees 8,4, handoffs 3,3 |
| `~/Library/Caches` | 10,6 | Codex 3,8, Homebrew 1,7, pip 1,1, ms-playwright 0,9 |
| `~/Downloads` | 18,6 | chứa `train+public_test` (dữ liệu, **giữ**), installer `.dmg/.pkg/.zip`, file `.psd` |

Có nhiều bản sao trùng nhau. Shard LLM gốc Qwen3.5-4B (4,96 GiB + 3,72 GiB) nằm ở **7 chỗ**: `models/hf-qwen3.5-4b`, hai thư mục `deployment-*`, `kaggle/deploy-c1l3e5-v4-01`, và ba gói `release/*`.

**Trạng thái dự án:** P (repo chính, `codex/lifemate-autopilot`) và R (`.worktrees/train`, `codex/lifemate-train`) vẫn đang chạy. R tôn trọng khoá dọn. BEST hiện tại là `C1+L3+E5+L5+ASR2`, Kaggle dev-A 22,73, public 22,59. Docker `pipeline-01` là bản nộp duy nhất hiện có. LLM main fine-tune vừa xong (`checkpoint-000200`) và đang chờ đánh giá theo `outputs/handoff/candidates.json` → `submission_requests`. **Người dùng vừa quyết định** dùng lại Mac cho các vòng ngắn (sửa prompt, chỉnh pipeline, train ngắn), còn job dài (fine-tune, public 634, submission) vẫn chạy trên Kaggle. Vì vậy phải giữ bộ model Mac của BEST.

## 2. Luật an toàn

### 2.1 Không bao giờ xoá, không di chuyển
- `.git/`, `.worktrees/` (không chạy `git worktree prune`, `git clean`, `git reset`, `git stash`, `gc --prune=now`), mọi file đã track và mọi thay đổi chưa commit.
- `~/Downloads/train+public_test`, `~/.kaggle*`, `~/.kaggle-venv`, `kaggle/accounts.local.json`, `zaic/.venv`, `~/.codex` ngoài thư mục `worktrees/`.
- Mọi file nhỏ trong `outputs/` (`*.json`, `*.jsonl`, `*.md`, `*.log`, `*.csv`, `*.txt`, `*.py`, `*.ipynb`, prediction). Chỉ được xoá **file nặng**: `*.safetensors`, `*.bin`, `*.pt`, `*.pth`, `*.gguf`, `*.npz`, `*.tar`, `*.tar.gz`, `*.zip`, `checkpoint-*/`, `original-format/`, `payload/`, `package/models/`, `dataset/package/`.

### 2.2 Bộ ĐANG DÙNG (thay cho PROTECTED cũ)
Chỉ những mục dưới đây được bảo vệ. Ghi vào `outputs/cleanup/2026-11-04-v2/active.txt`:
1. Model và đường dẫn trong `outputs/BEST.json` và `research/lifemate/BEST.json`, gồm `models/v7-b-asr2-8bit-01`, `models/v7-b-asr2-fp16-01`, bản LLM MLX của BEST (`models/qwen3.5-4b-4bit`), `models/hf-qwen3.5-4b`, `models/hf-qwen3-asr-original`, `outputs/e5-fewshot-bank-v4-02`, `outputs/e5-training-bundle-v4-01`.
2. Đường dẫn trong các mục **chưa đóng** của `outputs/handoff/candidates.json`, `pipeline-requests.json`, `public-requests.json`, `kaggle-claims.json`. Mục chưa đóng là mục có status khác `done`, `rejected`, `abandoned`, `discarded`, `failed`. Đọc thêm `research/lifemate/P-NOW.md` và file "NOW" của R nếu có.
3. Thư mục local của job Kaggle **đang RUNNING/QUEUED**, hoặc đã COMPLETE mà `results/` còn rỗng (chưa tải output). Kiểm bằng `~/.kaggle-venv/bin/kaggle kernels status` với đúng `KAGGLE_CONFIG_DIR`, và không in token.
4. `outputs/release/pipeline-01/` trừ file `.tar` (xem phần 4, mục D).
5. Thư mục có file sửa trong **2 giờ** gần nhất, thư mục đang được ghi trong `outputs/handoff/mac-model.json`, hoặc đang bị một tiến trình mở (kiểm bằng `lsof` cho từng ứng viên ≥ 1 GB).

Một đường dẫn chỉ được nhắc trong state lưu trữ, journal, HANDOFF cũ, hay mục đã đóng thì **không** được bảo vệ. Trước khi xoá loại đó, ghi tombstone (phần 3).

## 3. Tombstone và sao lưu Google Drive

**Tombstone:** với mỗi thư mục hoặc file nặng bị xoá, ghi `<đường dẫn>.DELETED.json` đặt cạnh nó (hoặc trong thư mục còn lại). Nội dung gồm `path`, `bytes`, `sha256` của từng file nặng (lấy lại từ `run-1448` nếu đã có), `deleted_at`, `reason` và `restore`. Trường `restore` ghi đúng một trong các cách lấy lại sau: `hf download <repo> --revision <rev>`, `kaggle kernels output <slug>` / `kaggle datasets download <slug>`, đường dẫn trên Drive, hoặc lệnh dựng lại kèm hash cần khớp. Gộp mọi tombstone vào `outputs/cleanup/2026-11-04-v2/tombstones.jsonl`.

**Google Drive:** người dùng đã kết nối Drive. Tìm thư mục Drive trên Mac bằng `ls ~/Library/CloudStorage/` (dạng `GoogleDrive-*/My Drive`). Nếu không thấy, không cài gì cả. Khi đó những mục cần sao lưu Drive thì giữ lại, ghi vào báo cáo "cần Drive", rồi làm tiếp phần còn lại.
- Thư mục đích: `My Drive/ZAIC2026-LifeMate-backup/<tên nhóm>/<tên gốc>`.
- Quy trình cho mỗi mục: `cp` vào Drive → so `shasum -a 256` bản trên Drive với bản gốc → chờ Drive tải lên xong → `fileproviderctl evict <file trên Drive>`. Lệnh này chỉ thành công khi file đã nằm trên cloud. Thử lại cách nhau 5 phút, tối đa 12 lần. Evict được thì mới xoá bản gốc trên máy.
- Không dùng trình duyệt hoặc API, không chia sẻ link. Thư mục Drive là của người dùng và để ở chế độ riêng tư.
- Nếu Drive ở chế độ "Mirror" (file vẫn chiếm chỗ trên máy sau khi tải lên), báo người dùng chuyển sang "Stream" và **không** sao lưu bằng cách copy, vì làm vậy chỉ nhân đôi dung lượng.

**Chỉ sao lưu Drive những thứ không lấy lại được từ HF hoặc Kaggle:**
- `outputs/release/pipeline-01/pipeline-01-chua-qua-cong-timeout.tar` (12,6 GiB). Đây là Docker nộp BTC và người dùng vẫn phải đưa lên Drive, nên làm luôn. Ghi đường dẫn Drive vào `outputs/release/pipeline-01/drive.json`.
- Checkpoint hoặc adapter đã tải về Mac mà Kaggle **không còn giữ**: kernel output đã quá hạn hoặc dataset đã bị xoá. Kiểm bằng `kaggle kernels output --dry-run` hay `kaggle datasets files`. Nếu Kaggle còn giữ thì không cần Drive, chỉ cần tombstone trỏ về Kaggle.
- Model đã fine-tune mà `models.json` không có `kaggle_source` hợp lệ.

## 4. Danh sách dọn (theo thứ tự lớn trước)

Với mỗi mục: kiểm luật ở phần 2 → ghi tombstone, và sao lưu Drive nếu cần → xoá. Dùng lệnh gốc khi có (`docker`, `hf cache rm`, `git worktree remove`, `pip cache purge`, `brew cleanup`). Với file trong `zaic`, dùng `rm` sau khi tombstone đã ghi xong. Ghi mỗi hành động vào `outputs/cleanup/2026-11-04-v2/actions.tsv`.

**A. Docker (~60–90 GiB)**
1. `docker system df -v` và `docker image ls --digests`. Giữ image có ID `sha256:7b5dd5ed…` của pipeline-01 (xem `pipeline-01/image.json`) cùng `runtime_image_id` `sha256:85fcd34a…`. Xoá các image LifeMate còn lại và image không còn dùng. Trước khi xoá, ghi tag, ID và size vào tombstone.
2. `docker builder prune -f --keep-storage 15GB`. Không dùng `--volumes`.
3. Sau khi prune, đo `du -h ~/Library/Containers/com.docker.docker/Data/vms/0/data/Docker.raw`. Docker Desktop tự trả dung lượng của `Docker.raw` về cho macOS. Nếu sau 10 phút vẫn không giảm, chạy `osascript -e 'quit app "Docker"'`, đợi 30 giây, rồi `open -a Docker` và đo lại.

**B. Bản sao LLM gốc trong `zaic/outputs` (~40 GiB)**
- `outputs/deployment-c1l3-v4-01/`, `outputs/deployment-c1l3e5-v4-01/`: gói v4, đã bị thay. Xoá các file nặng.
- `outputs/kaggle/deploy-c1l3e5-v4-01/dataset/package/`: bản sao gói v4 đã upload lên Kaggle. Xoá, giữ `results/` và metadata.
- `outputs/release/v7-c-fixedfp16-smoke-package-01/`, `outputs/release/v7-c-exactcache-smoke-package-01/`: gói smoke cũ, bị pipeline-01 thay. Xoá file trọng số, giữ manifest. Muốn dựng lại thì dùng `package_sha256` trong `cuda.json`.

**C. `outputs/kaggle/*` (~30 GiB)**: với job đã COMPLETE và `results/` đã có dữ liệu:
- Xoá `payload/`, `dataset/bundle.tar.gz`, `dataset/package/`, `upload/*.tar.gz`. Đây là bản sao những gì đã đẩy lên Kaggle. Tombstone trỏ về slug dataset hoặc kernel.
- Xoá `results/**/checkpoint-*` trung gian. Chỉ giữ checkpoint đã được chọn trong `models.json`/`candidates.json` (ví dụ `checkpoint-000200` của main) **nếu** nó là bản duy nhất. Nếu Kaggle còn giữ output thì xoá luôn bản local và để tombstone.
- Xoá `results/**/merged-asr/model.safetensors` khi trùng hash với `models/v7-b-asr2-fp16-01` (`301ea95a…`).

**D. `outputs/release/pipeline-01/…tar` (12,6 GiB)**: sao lưu Drive theo phần 3 rồi xoá bản trên máy. Image vẫn còn trong Docker, nên lấy lại được bằng `docker save` (so `image_id`). Không có Drive thì giữ file này.

**E. `zaic/models` (~17 GiB)**: xoá những model không thuộc bộ ĐANG DÙNG:
- Bản cũ, tải lại được từ HF: `qwen3-4b-instruct-2507-mlx-4bit`, `qwen3-asr-0.6b-8bit`, `hf-qwen3-asr-native-v4-01`, `hf-qwen3-asr-native-v4-02` (dùng khi chạy v4, nay đã có ASR2).
- Bản fine-tune đã bị thay: `qwen3-asr-0.6b-bf16-v5-01` (A1 bf16 bỏ), `v6-asr-ft-8bit-01`, `v6-asr-ft-bf16-01`, `p2-asr-ft-396-fp16-v5-02`. Không có trên Kaggle hoặc HF thì sao lưu Drive trước.
- `v7-b-llm-fast-fp16-01` (8,5 GiB) và `v7-b-llm-fast-4bit-01` (2,2 GiB): LLM bản nhanh, **đã bị loại** (−4,68). Xoá nếu `kaggle_source` trong `models.json` còn tồn tại, nếu không thì sao lưu Drive trước.
- `outputs/model-research/PhoWhisper-medium`, `outputs/model-research/whisper-large-v3-turbo`: tải lại được từ HF.
- `outputs/*-convert-*/original-format/`: trung gian chuyển đổi.

**F. Ngoài `zaic`, an toàn (~10–20 GiB)**
- `/private/tmp/taskbar-hero-*`: clone tạm. Xoá những bản có `git status` sạch, HEAD đã có trên remote, và không tiến trình nào đang dùng. Bản không đạt thì chỉ xoá `node_modules/`, vì tạo lại được bằng `npm ci`.
- `~/Library/Caches`: `pip cache purge`, `brew cleanup -s --prune=all`, `~/Library/Caches/ms-playwright` (bản Playwright cũ không còn dùng). Không xoá cache của app Codex khi Codex đang mở.
- `~/.codex/worktrees/*`: dùng lại luật của lượt 1, nhưng bỏ điều kiện "không sửa trong 48 giờ" nếu worktree sạch và đã push.
- `zaic/.venv-torch-check`, `zaic/.venv-full`, `zaic/.venv-asr-reference`: xoá những venv không có lệnh nào trong hàng đợi **đang mở** của P/R dùng tới. Ghi lệnh tạo lại vào tombstone.

**G. Chỉ liệt kê, không xoá (người dùng tự quyết)**
- `sc203` (37,7 GiB), nhất là `.worktrees/sonicmaster-kaggle/.qa` 29 GiB. Đây là dự án khác, chỉ dọn khi người dùng nhắn đúng "dọn sc203".
- `~/Downloads`: installer `.dmg/.pkg/.zip`, video, `.psd`. Ghi danh sách kèm dung lượng.
- `~/Library/Application Support/Claude` (VM 10,6 GiB), iOS Simulator (7,5 GiB), `~/mlx-benchmark` (5 GiB).

## 5. Kiểm trước và sau (bắt buộc)
- Trước: `df -h /System/Volumes/Data`, chạy `LIFEMATE_DATA_ROOT=… .venv/bin/python -m unittest` (đúng lệnh trong AGENTS.md), hash ASR BEST (FP16 `301ea95a…`, MLX 8-bit `cca4c980…`), `git status` của repo chính và các worktree.
- Sau: chạy lại toàn bộ. Unittest phải không tăng lỗi, hash phải khớp, `git status` phải không đổi, `docker image inspect` pipeline-01 phải OK, mọi đường dẫn trong `active.txt` phải còn nguyên.
- Nếu có kiểm nào đỏ: khôi phục theo tombstone, ghi lý do, rồi kiểm lại.

## 6. Bàn giao
- Ghi `outputs/handoff/cleanup-2026-11-04-v2.md` (≤ 40 dòng). Nội dung: đã xoá gì theo nhóm, những đường dẫn đã mất mà prompt hoặc hàng đợi cũ có thể nhắc tới, cách lấy lại (đọc `tombstones.jsonl`), và đường dẫn Drive của tar pipeline-01.
- Không sửa BEST. Không sửa state hay HANDOFF của R. Với P, chỉ thêm một dòng vào HANDOFF trỏ tới file bàn giao. Không commit file dọn (`outputs/` đã gitignore).
- Báo cáo trong chat: dung lượng trống trước → sau, bảng GiB theo nhóm A–F, danh sách những gì còn giữ kèm một dòng lý do, những mục "cần Drive" (nếu có), tổng GiB của nhóm G. Sau đó xoá khoá dọn và áp dụng `research/lifemate/disk-policy.md` từ lượt sau.
