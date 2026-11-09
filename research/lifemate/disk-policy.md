# Luật dung lượng Mac (P và R) — `research/lifemate/disk-policy.md`

> User override, 2026-11-09: the old Docker pipeline is abandoned and is not the official submission pipeline. Its images, build cache and tar may be removed; earlier instructions to preserve pipeline-01/pipeline-03 shipping images or tar no longer apply. Preserve current BEST sources, canonical weights, every retained checkpoint, active jobs and the unbuilt Solution 2 skeleton. Rebuild a Docker runtime only when needed for the measured final winner. Evidence: `outputs/handoff/cleanup-2026-11-09-deep.md`.

> Một bộ luật duy nhất về đĩa cho cả P và R. File này **khớp với mục 3 của `codex-v8.2-phan-luong.md` và mở rộng mục đó** (cùng ngưỡng 120 và 60, thêm mức 200 để dọn sớm). Chỗ nào hai file nói khác nhau thì theo file này. P và R nhận file qua INBOX, không cần dán tay.

## 1. Ngưỡng dung lượng trống (đơn vị GB = GiB, đo bằng `df -g /System/Volumes/Data`)

| Trống | Phải làm |
|---|---|
| ≥ 200 | Bình thường. |
| 120–200 | Trước khi ghi một thứ > 5 GB (gói, image, model, tải output) phải dọn theo mục 3 trước. |
| 60–120 | **Không bắt đầu job mới trên Mac**, không build Docker, không tải output lớn. Dọn mục 3 trước. Job Kaggle đang chạy vẫn theo dõi bình thường. |
| < 60 | **Dừng mọi job trên Mac**, ghi HANDOFF và nhắn người dùng. Không tự xoá thứ đang dùng. |

Kiểm `df` ở đầu mỗi lượt, trước mỗi job trên Mac, mỗi lần tải output và mỗi lần build Docker. Ghi số đo vào dòng trạng thái của lượt.

## 2. Giới hạn số bản giữ trên Mac

- **models/**: chỉ giữ bộ của BEST (ASR2 8-bit + FP16, LLM MLX 4-bit + HF FP16 gốc, ASR gốc), cùng **tối đa 2 ứng viên** đang đánh giá. Ứng viên bị loại thì xoá trong lượt đó, theo mục 4.
- **outputs/release/**: tối đa 2 gói, gồm gói của BEST hiện tại và một ứng viên. Tối đa **1** file `docker save .tar` trên Mac. Sau khi tar đã lên Drive (mục 4), xoá bản trên máy.
- **Docker**: tối đa 2 image LifeMate (BEST và ứng viên). Sau mỗi lần build, chạy `docker builder prune -f --keep-storage 15GB` và `docker image prune -f`.
- **outputs/kaggle/<job>/**: sau khi push thành công và Kaggle báo version, xoá `payload/`, `dataset/package/`, `dataset/*.tar.gz`, `upload/*.tar.gz` trong lượt đó. Chỉ giữ manifest, sha256 và slug.
- **Tải output Kaggle về Mac**: chỉ tải prediction, metrics, log và adapter hoặc checkpoint **được chọn**. Không tải checkpoint trung gian. Không tải model đã merge (> 1 GiB) về nếu Mac không cần chạy nó. Khi cần, dùng `kaggle_source`.
- **Không nhân bản model khi đóng gói**: dùng `cp -c` (APFS clone, không tốn thêm chỗ) hoặc symlink hay hardlink thay cho copy thường. Code Python dùng `shutil.copy*` cho file > 500 MB thì đổi sang `subprocess.run(["cp", "-c", src, dst])` khi chạy trên macOS, còn trên Linux/Kaggle thì giữ copy thường. Đây là thay đổi code của P, nhớ kèm test.
- **Cache**: không để `~/.cache/huggingface` giữ bản thứ hai của model đã có trong `models/`. Khi tải model mới, tải thẳng vào `models/<tên>` bằng `hf download --local-dir`.

## 3. Dọn định kỳ (sau mỗi job hoặc khi chạm ngưỡng 200 GiB)

1. Làm mục 2 cho job hay gói vừa xong.
2. Xoá model, gói và image của mọi ứng viên có trạng thái `rejected`, `discarded` hoặc `abandoned`.
3. `docker builder prune -f --keep-storage 15GB`.
4. Ghi một dòng vào `outputs/cleanup/ledger.jsonl` gồm `time`, `session`, `freed_gib`, `df_after_gib`, `items`.

Chỉ được xoá trong `zaic`, theo đúng luật của `research/lifemate/codex-cleanup-v2.md`: chỉ xoá file nặng, giữ mọi file nhỏ làm provenance, và ghi tombstone `<path>.DELETED.json` (sha256 cùng cách lấy lại). Không xoá gì ngoài `zaic`. Không xoá `.git`, `.worktrees`, dữ liệu, token, `.venv`, hay bộ ĐANG DÙNG.

## 4. Sao lưu Google Drive (người dùng đã kết nối)

- Thư mục Drive trên Mac: `~/Library/CloudStorage/GoogleDrive-*/My Drive/ZAIC2026-LifeMate-backup/`.
- Chỉ sao lưu những thứ **không lấy lại được** từ HF hay Kaggle: tar Docker sắp nộp, checkpoint hoặc adapter được chọn mà Kaggle sắp hết hạn giữ hoặc đã xoá, model fine-tune không có `kaggle_source`.
- Quy trình: `cp` → so `shasum -a 256` → `fileproviderctl evict <file trên Drive>` (lệnh này chỉ thành công khi file đã lên cloud) → xoá bản gốc trên máy, ghi tombstone kèm đường dẫn Drive.
- Không chia sẻ link, không dùng trình duyệt. Nộp hay chia sẻ cho BTC vẫn do người dùng tự làm. Sao lưu vào Drive của chính người dùng theo mục này là được phép, luật cũ "không nộp Drive" chỉ áp dụng cho việc nộp BTC. Ghi vị trí mới vào `docs/handover/RESOURCES.md` (theo v8.2).

## 5. Ai làm gì

- **P**: sở hữu file này và dọn `outputs/release/`, Docker, các job Kaggle của mình. Thêm `scripts/disk_guard.py` (stdlib, có test). Script in `df`, liệt kê các vi phạm mục 2 và đề xuất lệnh dọn ở chế độ `--dry-run` mặc định. Chỉ khi chạy với `--apply` thì mới xoá các mục thuộc mục 2/3, kèm tombstone.
- **R**: dọn `models/` ứng viên đã bị loại của mình và các job Kaggle của mình. Gọi `scripts/disk_guard.py` khi đã có. Không đụng `release/` hay Docker.
- Không bên nào xoá đồ của bên kia. Thấy đồ của bên kia vi phạm thì ghi vào `outputs/handoff/disk-requests.json` để bên kia xử lý ở lượt sau.
