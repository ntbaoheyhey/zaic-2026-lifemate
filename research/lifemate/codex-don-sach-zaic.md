# Codex: dọn sạch ZAIC/LifeMate khỏi Mac sau cuộc thi (17/11/2026)

> Dán vào **một phiên Codex mới** mở ở `~/Documents/ChatGPT/zaic`. Phiên này chỉ quét, lưu trữ lên GitHub và xoá. Không train, không chạy model, không gọi Kaggle để chạy job, không nộp gì lên portal. Không dùng helper/subagent. Trả lời người dùng bằng tiếng Việt, mỗi tin trong chat ≤ 25 dòng.

## Bối cảnh

Cuộc thi Zalo AI Challenge 2026, track LifeMate, đã đóng (hạn chót 16/11 23:59). Người dùng cần máy cho dự án khác và muốn **dọn sạch mọi dữ liệu ZAIC trên Mac**: từ Docker đến file trên đĩa. Luật chung:

- Cái gì đáng giữ (code, prompt, ghi chú nghiên cứu, script, kết quả nhỏ, log điểm, tổng kết, `SUBMIT.md` có MD5/SHA của tar cuối) thì **commit và push lên GitHub**.
- Cái gì không push được (trọng số, tar, dataset, cache, venv, image Docker) thì **xoá**.
- Thứ tự bắt buộc: **Pha 1 quét sâu → DỪNG chờ người dùng duyệt → Pha 2 push → Pha 3 kiểm push trên remote → Pha 4 xoá → Pha 5 báo cáo.** Không xoá bất cứ thứ gì trước khi Pha 3 đạt.

Repo: `github.com/ntbaoheyhey/zaic-2026-lifemate` (private), nhánh làm việc `codex/lifemate-autopilot`. Lúc viết prompt, nhánh này có **20 commit chưa push** và khoảng **319 file dirty/untracked** (thư mục `work/` chưa track; `outputs/` và `models/` bị `.gitignore`). Có các worktree: `.worktrees/{lb,ship,sub,train,laneD,v26d,c-asr}` và `~/.codex/worktrees/{c-asr,lifemate-v25-d,v26d}/zaic`. Kiểm lại số liệu này, đừng tin mù.

Thư mục ghi log của phiên dọn: `~/zaic-cleanup-2026-11-17/` (nằm **ngoài** repo vì repo sẽ bị xoá ở cuối). Gọi tắt là `$CL`.

---

## 1. Tuyệt đối không đụng (thắng mọi luật khác)

- **Dự án khác:** `~/taskbar-hero*`, `/Users/bao/Developer/REA-TBH`, `~/Developer/**`, `sc203`, `CS252`, mọi thư mục trong `~/Documents/ChatGPT` ngoài `zaic`, `~/mlx-benchmark`, `~/.kandev`. Chỉ được đọc để kiểm xem chúng có dùng chung model/cache/image với ZAIC không.
- **Google Drive / iCloud:** không bao giờ `rm` bất cứ thứ gì trong `~/Library/CloudStorage/**` hay iCloud Drive (xoá ở đó là xoá trên Drive). Bản tar cuối trên Drive **phải giữ** (ban tổ chức có thể yêu cầu tái lập trước khi công bố kết quả). Nếu file Drive đang chiếm chỗ local thì chỉ được `fileproviderctl evict <file>` (bỏ bản cache, file vẫn trên Drive).
- **Hệ thống và app khác:** `~/Library/Application Support`, `~/Library/Containers` (trừ việc đo Docker), Mail, Messages, Photos, Xcode, Homebrew, `~/.npm`, `~/.ssh`, `~/.gitconfig`, `gh auth`, keychain. Không `sudo`.
- **Codex:** `~/.codex/` (sessions, config, auth) giữ nguyên, **trừ** các worktree ở `~/.codex/worktrees/*` đã chứng minh là của repo zaic (Pha 4).
- **Docker ngoài dự án:** image, container, volume không chứng minh được thuộc ZAIC.
- **Không chạy** `docker system prune`, `docker volume prune` toàn cục, `rm -rf ~/Library/Caches/*`, `git clean -fdx`, `git reset --hard`, `git push --force`, xoá nhánh trên remote, hay đổi visibility repo.
- **Không push** dữ liệu thi (audio, `train/`, `public_test/`, `private_test/`, các bản copy/subset jsonl của dataset), trọng số, tar, file > 50 MB, và bí mật (mục 4.3).

## 2. Thế nào là "thuộc ZAIC" (cần bằng chứng, tên giống thôi chưa đủ)

| Loại | Bằng chứng |
|---|---|
| `~/Documents/ChatGPT/zaic` và mọi thứ bên trong | Mặc định thuộc ZAIC |
| Worktree/clone ở bất cứ đâu | `git remote -v` trỏ về `zaic-2026-lifemate`, hoặc `git rev-parse --git-common-dir` trỏ về `zaic/.git` |
| Docker image/container/volume | Tên, tag hoặc label chứa `lifemate`, `zaic`, `zaic26`; hoặc base image mà Dockerfile trong repo `FROM` tới và không image ngoài ZAIC nào dùng (`docker image ls --filter ancestor=...`, `docker history`); hoặc container tạo từ image ZAIC |
| Model trong `~/.cache/huggingface/{hub,xet}`, `~/.cache/mlx*`, `~/.cache/torch`, `~/.cache/modelscope`, `~/.ollama`, `~/.lmstudio` | Tên repo HF xuất hiện trong code/config/script của zaic (`grep -rhoE "[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+" configs scripts research kaggle work` lọc theo danh sách repo trong cache), **và** không xuất hiện trong `taskbar-hero*` / `REA-TBH` (grep chỉ đọc) |
| Venv/conda env ngoài repo (`~/.kaggle-venv`, `~/miniforge3/envs/*`, `~/.pyenv/versions/*/envs/*`, `~/.virtualenvs/*`) | `pyvenv.cfg`, tên env, hoặc script trong zaic gọi tới nó, và không dự án khác gọi tới |
| File trong `~/Downloads`, `~/Desktop`, `~/Documents` ngoài repo, `~/.Trash`, `/private/tmp`, `$TMPDIR` (`/private/var/folders/*/*/T`) | `sha256` trùng file trong zaic; hoặc tên chứa `zaic`, `lifemate`, `zalo`, slug kernel/dataset Kaggle của dự án (lấy từ `kaggle/`, `outputs/kaggle/`); hoặc archive Kaggle output/submission LifeMate (liệt kê nội dung archive để xác nhận, không giải nén); hoặc thư mục tạm do script repo tạo |
| `~/Downloads/train+public_test` | Dữ liệu thi gốc (train.jsonl có nhãn, 1,545 dòng + audio). Thuộc ZAIC. **Không push**, xoá ở Pha 4 (tải lại được từ portal BTC). |
| `~/.kaggle`, `~/.kaggle-acc*`, `kaggle/accounts.local.json` | Credential Kaggle của nhóm. **Không push.** Mặc định GIỮ (gần như 0 dung lượng); chỉ xoá nếu người dùng ghi rõ trong lúc duyệt. |

Không có bằng chứng → `NGOÀI`: chỉ đo, ghi vào bảng "ngoài dự án", không đụng.

## 3. Pha 0: an toàn trước khi bắt đầu

1. `mkdir -p $CL`. Copy prompt này vào `$CL/PROMPT.md`.
2. Kiểm không còn tiến trình ZAIC nào chạy: `ps aux | grep -iE "zaic|lifemate|mlx_lm|kaggle|predict.sh|vllm"`, `docker ps`, các lockdir trong `outputs/handoff/*.lockdir`, `lsof +D` trên thư mục ≥ 1 GB. Có tiến trình của phiên Codex cũ (v28…) đang chạy thì **dừng lại và báo người dùng**, không tự kill.
3. Kiểm job Kaggle còn RUNNING (đọc `outputs/handoff/**/claims*.json`, `LANES.json`): chỉ liệt kê, không huỷ, không tải output.
4. `df -h /System/Volumes/Data > $CL/before.txt`; `tmutil listlocalsnapshots / >> $CL/before.txt` (snapshot APFS có thể giữ chỗ sau khi xoá).

## 4. Pha 1: QUÉT SÂU toàn máy (chỉ đọc, không ghi gì ngoài `$CL`)

Người dùng yêu cầu quét **sâu**, không quét sơ. Bỏ qua lỗi quyền (`2>/dev/null`), không `sudo`.

### 4.1 Bản đồ toàn máy

**Không giới hạn phạm vi quét.** Quét toàn bộ ổ đĩa, không có danh sách thư mục cho phép: `/` (gồm `/Users` của mọi user đọc được, `/private`, `/opt`, `/usr/local`, `/Library`, `/Applications`, `/var`), mọi ổ ngoài đang gắn trong `/Volumes/*`, và mọi thư mục ẩn. Quét chỉ đọc. Các dự án khác, thư mục hệ thống và Google Drive cũng được quét và đo, nhưng mục 1 vẫn cấm xoá chúng. Riêng `~/Library/CloudStorage/**`, chỉ liệt kê tên và kích thước, không đọc nội dung hay tính hash (làm vậy sẽ kéo file từ Drive về máy).

- `df -h` (mọi volume), `diskutil apfs list | grep -E "Capacity|Volume|Role"` để biết volume nào chiếm chỗ.
- `du -xhd 3 / 2>/dev/null | sort -hr | head -250` (rồi `du -xhd 3 /System/Volumes/Data` vì đó là nơi dữ liệu thật nằm), và `du -hd 2 /Volumes/* 2>/dev/null | sort -hr | head -80`.
- `du -xhd 4 ~ 2>/dev/null | sort -hr | head -250`
- `du -xhd 2 /private/tmp /private/var/folders/*/*/T /private/var/folders/*/*/C ~/.Trash /opt /usr/local /Library/Caches 2>/dev/null | sort -hr | head -80`
- `du -sh ~/.cache/* ~/Library/Caches/* 2>/dev/null | sort -hr | head -60` (đặc biệt `~/.cache/huggingface`, `~/.cache/pip`, `~/Library/Caches/pip`, `~/.cache/uv`, `~/Library/Caches/uv`, `~/.cache/mlx*`, `~/.cache/torch`, `~/.conda/pkgs`, `~/miniforge3/pkgs`)
- `find ~ -xdev -type f -size +200M 2>/dev/null` (bỏ Mail, Photos, CloudStorage) kèm kích thước, mtime, atime.
- Tìm theo tên trên toàn `~`: `find ~ -xdev \( -iname "*zaic*" -o -iname "*lifemate*" -o -iname "*zalo*" -o -iname "*qwen*asr*" -o -iname "*.safetensors" -o -iname "*.gguf" -o -iname "*.tar" -o -iname "*.tar.gz" \) -not -path "*/Library/CloudStorage/*" 2>/dev/null`.
- Mọi repo git ngoài zaic: `find ~ -xdev -name .git -maxdepth 6 2>/dev/null`, rồi `git -C <dir> remote -v` để tìm clone/worktree zaic ở chỗ khác.
- **Docker** (nếu Docker Desktop đang chạy; không tự mở nếu đang tắt, ghi "Docker tắt" vào manifest và nhắc người dùng mở rồi chạy lại riêng mục này): `docker system df -v`, `docker image ls -a --digests`, `docker ps -a`, `docker volume ls`, `docker buildx du --verbose | tail -40`, kích thước `~/Library/Containers/com.docker.docker/Data/vms/0/data/Docker.raw` (cả `ls -lh` lẫn `du -h`, vì file sparse).
- **Hugging Face:** `hf cache scan` (hoặc `huggingface-cli scan-cache`), liệt kê từng repo, revision, dung lượng.
- **Kaggle CLI downloads:** `~/.kaggle*/`, các thư mục `kaggle` output đã tải ở Downloads/Desktop/tmp, `~/.kaggle-venv`.
- **Thùng rác:** `ls -la ~/.Trash`, chỉ ghi các mục thuộc ZAIC theo mục 2.

### 4.2 Quét sâu trong repo zaic
- `du -xhd 4 . 2>/dev/null | sort -hr | head -250`
- `find . -xdev -type f -size +50M -not -path './.git/*'` kèm size/mtime.
- `sha256` mọi file ≥ 300 MB trong zaic và mọi file ≥ 300 MB ở ngoài đang nghi thuộc ZAIC, để phát hiện bản trùng (tar, checkpoint, model copy). Lưu `$CL/hashes.tsv`. Lưu ý thư mục release dùng **hardlink**: đo bằng `find -printf '%i %n %s'` hoặc `stat -f '%i %l %z'`, đếm mỗi inode một lần.
- Git: `git status --porcelain=v1 | wc -l`, `git for-each-ref refs/heads --format='%(refname:short)'` rồi với từng nhánh `git rev-list --count <b> --not --remotes` (nhánh có commit chưa có trên remote), `git stash list`, `git tag --list` so với `git ls-remote --tags origin`, `git worktree list --porcelain`. Làm tương tự trong **mọi** worktree còn tồn tại trên đĩa (status dirty, untracked).
- `gh repo view ntbaoheyhey/zaic-2026-lifemate --json visibility,diskUsage` (phải là PRIVATE; nếu PUBLIC thì dừng lại hỏi trước khi push bất kỳ kết quả nào).
- Tìm bản ghi tar cuối: `SUBMIT.md` mới nhất trong `outputs/release/**`, `work/v27/README-c720*`, `outputs/handoff/v28*/**` (tar c720 dự kiến MD5 `0e4c5ece…`, 15,758,030,348 B; fallback S2 MD5 `374c4b8e…`). Xác định tar nào thực sự là bản nộp cuối và link Drive của nó. Kiểm xem bản trên Drive có tồn tại không (nếu thư mục Drive được mount ở `~/Library/CloudStorage/GoogleDrive-*`, chỉ `ls`/`stat`, không mở file lớn).

### 4.3 Phân loại: lập danh sách push và danh sách xoá

**A. PUSH lên GitHub** (mỗi file ≤ 10 MB, tổng thêm mới ≤ 500 MB; vượt thì ưu tiên theo thứ tự dưới và ghi phần còn lại vào manifest là "không push, xoá"):
1. Mọi commit chưa push trên mọi nhánh local (kể cả nhánh của từng worktree), mọi tag chưa có trên remote, mọi stash (biến thành nhánh `archive/stash-<n>`).
2. Thay đổi dirty/untracked trong repo chính và từng worktree mà không bị ignore: code, script, test, config, `work/**` (file nhỏ), `research/**`, `docs/**`, `kaggle/**` (trừ credential), `notebooks/**` (xoá output cell lớn nếu notebook > 2 MB).
3. File nhỏ có giá trị trong `outputs/` và `models/` (bị ignore, dùng `git add -f` có chủ đích): `*.md`, `*.json`, `*.yaml`, `*.toml`, `*.txt`, `*.csv`, `*.tsv`, `*.py`, `*.sh`, `*.log` ≤ 1 MB, `*.html` ≤ 2 MB; manifest model (`config.json`, `adapter_config.json`, `tokenizer_config.json`, `SUBMIT.md`, `image.json`, file hash/MD5/SHA, `cuda.json`), `BEST.json`, `PUBLIC.md` và mọi log điểm public, `tombstones.jsonl`, RESULTS/BOARD/NOW/HANDOFF.
4. Kết quả `*.jsonl` chỉ khi là **dự đoán/submission public** hoặc metrics, ≤ 2 MB mỗi file (ví dụ các file nộp public đã ghi điểm). **Không** push `*.traces.jsonl` lớn, dev/train subset, hay bất kỳ jsonl chứa câu/nhãn của dataset.
5. Một file tổng kết mới `docs/FINAL-SUMMARY.md` do bạn viết (≤ 150 dòng): pipeline cuối (ASR + LLM + controller), điểm public tốt nhất và lịch sử điểm chính, tar đã nộp (tên, size, MD5, SHA256 nếu có, link Drive), model/base HF và cách tái lập từ repo + Drive, các bài học chính, danh sách thứ đã xoá kèm cách lấy lại.

**B. XOÁ** (sau khi Pha 3 đạt): trọng số (`*.safetensors`, `*.gguf`, `*.bin`, `*.pt`, `*.npz` model), checkpoint, tar/tar.gz, `models/`, `outputs/` sau khi đã lấy file nhỏ, venv (`.venv*`, `outputs/handoff/**/api-venv`, `~/.kaggle-venv`), cache (`__pycache__`, `.ruff_cache`, `.pytest_cache`, `.codex-orchestrator*` sau khi đã push phần nhỏ), worktree, dataset, image/container/volume/build cache Docker của ZAIC, model HF/MLX của ZAIC, file ZAIC ở Downloads/Desktop/tmp/Trash, cuối cùng là cả thư mục `~/Documents/ChatGPT/zaic`.

**C. NGƯỜI DÙNG QUYẾT** (đưa vào manifest kèm dung lượng và lệnh viết sẵn, mặc định không làm):
- Credential Kaggle `~/.kaggle*` (mặc định giữ).
- Cache chung không riêng ZAIC: `~/Library/Caches/pip`, `~/.cache/pip`, `~/.cache/uv`, `~/.conda/pkgs` (xoá an toàn, chỉ tốn thời gian tải lại cho dự án mới; mặc định đề xuất XOÁ nhưng phải được duyệt).
- Base image Docker công khai (`python`, `nvidia/cuda`, `pytorch/*`, `vllm/*`, `ubuntu`) mà dự án khác có thể dùng.
- Docker build cache **nếu** máy có image ngoài ZAIC (vì `docker builder prune` không lọc được theo dự án). Nếu mọi image còn lại đều thuộc ZAIC hoặc là base image ZAIC thì build cache coi là của ZAIC, đưa vào nhóm B.
- Tar cuối local: đề xuất XOÁ **chỉ khi** đã xác nhận bản trên Drive tồn tại (cùng tên, cùng size; MD5 nếu Drive đã sync local). Chưa xác nhận được thì đề xuất GIỮ và hỏi người dùng.

### 4.4 Manifest và DỪNG

Ghi:
- `$CL/manifest.tsv`: mỗi dòng một mục ≥ 10 MB (hoặc mọi file sẽ push): `đường_dẫn, dung_lượng, loại, nhóm(A/B/C/NGOÀI), quyết_định, lý_do, bằng_chứng, cách_lấy_lại`.
- `$CL/push-list.txt`: danh sách chính xác file sẽ commit (đường dẫn, size), tổng số file và tổng dung lượng; danh sách nhánh/tag/stash sẽ push.
- `$CL/MANIFEST.md` (≤ 120 dòng): dung lượng trống hiện tại; tổng sẽ giải phóng (ước tính, đếm inode một lần); bảng theo nhóm (Docker, HF/MLX cache, repo zaic theo thư mục con, worktree, venv, dataset, Downloads/tmp/Trash, khác); top 20 mục lớn nhất sẽ xoá; số commit/nhánh/file sẽ push; tar cuối và trạng thái bản Drive; danh sách nhóm C kèm lệnh; bảng "ngoài dự án, chỉ đo" (top 15 mục lớn nhất trên máy không thuộc ZAIC); mục nào chưa chắc và vì sao.

Sau đó **DỪNG**. Báo trong chat (≤ 25 dòng): trống hiện tại → ước tính sau dọn, 5 nhóm lớn nhất sẽ xoá, số thứ sẽ push, tar cuối và Drive, các mục nhóm C cần trả lời, đường dẫn `$CL/MANIFEST.md`. Kết thúc bằng câu: *"Trả lời **ĐỒNG Ý** để push rồi xoá theo manifest, hoặc ghi mục nào muốn đổi."* Không làm Pha 2 cho tới khi người dùng trả lời. Nếu người dùng sửa, cập nhật manifest rồi làm theo bản đã sửa.

## 5. Pha 2: push lên GitHub

1. `git fetch origin --prune --tags`.
2. Repo chính: push 20 commit chưa push của `codex/lifemate-autopilot` như cũ (`git push origin codex/lifemate-autopilot`, không force). Rồi `git switch -c archive/zaic-2026-final` (giữ nguyên working tree), stage đúng `push-list.txt` (`git add` cho file không ignore, `git add -f` cho file nhỏ trong `outputs/`/`models/`), thêm `docs/FINAL-SUMMARY.md` và `docs/cleanup/MANIFEST.md` (bản copy của `$CL/MANIFEST.md`, không kèm bí mật).
3. Từng worktree có thay đổi: tạo nhánh `archive/wt-<tên>` từ HEAD của nó, commit phần thuộc nhóm A, push. Nhánh local có commit chưa push: `git push origin <nhánh>` (đổi tên thành `archive/<nhánh>` nếu trùng tên với nhánh remote đã phân kỳ, không force). Stash: `git stash branch` hoặc `git branch archive/stash-<n> stash@{n}` rồi push. Tag thiếu: `git push origin <tag>`.
4. **Trước mỗi commit** (bắt buộc):
   - Không file staged nào > 50 MB (`git diff --cached --numstat` + `stat`); không có `*.safetensors|*.gguf|*.tar|*.wav|*.mp3|*.pt|*.bin`.
   - Quét bí mật trên nội dung staged: `gitleaks protect --staged` nếu có, nếu không thì `git diff --cached | grep -nE '"key"\s*:\s*"[0-9a-f]{32}"|KGAT_[A-Za-z0-9]+|hf_[A-Za-z0-9]{30,}|ghp_[A-Za-z0-9]{30,}|github_pat_|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY|"username"\s*:.*"key"'` và chặn mọi file tên `kaggle.json`, `accounts.local.json`, `.env*`, `*.pem`, `*.key`. Có kết quả thì bỏ file đó khỏi stage (hoặc che giá trị) và ghi vào manifest.
   - Không có file nằm trong `train/`, `public_test/`, `private_test/`, `train+public_test/`.
5. Commit theo lô ≤ 200 MB mỗi lô, message dạng `archive: <nhóm> (ZAIC 2026 final cleanup)`. Push từng lô (`git push -u origin archive/zaic-2026-final`), thử lại tối đa 4 lần khi lỗi mạng. Bị từ chối vì file lớn thì gỡ file đó khỏi lịch sử lô **chưa push** (`git reset --soft HEAD~1`, bỏ file, commit lại), không bao giờ force push.
6. Không mở PR, không merge, không xoá nhánh nào trên remote.

## 6. Pha 3: kiểm push trên remote (cổng bắt buộc trước khi xoá)

Tất cả phải đạt, ghi kết quả vào `$CL/push-verify.txt`:
1. `git fetch origin`; với mọi nhánh local (repo chính + mọi worktree + nhánh archive) `git rev-list --count <b> --not --remotes` = 0.
2. `git ls-remote origin` có đủ nhánh `archive/*` và tag; SHA khớp local.
3. Clone sạch để đối chiếu: `git clone --depth 1 --branch archive/zaic-2026-final https://github.com/ntbaoheyhey/zaic-2026-lifemate.git $CL/verify-clone`; mọi đường dẫn trong `push-list.txt` có mặt; `sha256` của 20 file ngẫu nhiên + `docs/FINAL-SUMMARY.md` + mọi `SUBMIT.md` khớp bản local. Xong thì xoá `$CL/verify-clone`.
4. `git status --porcelain` ở repo chính và mọi worktree: chỉ còn file thuộc nhóm B (đã ghi trong manifest là sẽ xoá, không push). Bất kỳ file nào không nằm trong push-list và cũng không nằm trong danh sách xoá: dừng, xếp loại, push nếu thuộc A.

Một mục không đạt: **không chuyển sang Pha 4**, sửa rồi kiểm lại. Sau 3 lần vẫn không đạt: dừng và báo người dùng kèm lỗi.

## 7. Pha 4: xoá

Ghi mỗi hành động vào `$CL/actions.tsv` (thời điểm, đường dẫn/ID, dung lượng, lệnh, kết quả). Trước khi xoá mỗi mục lớn, kiểm lại mục 1 và `lsof`. Thứ tự:

1. **Docker** (chỉ mục đã duyệt): `docker rm` container ZAIC đã dừng → `docker image rm` image ZAIC (theo ID, cả tag `<none>` sinh từ Dockerfile repo) → `docker volume rm` volume ZAIC không gắn container → `docker builder prune -af` **chỉ khi** build cache đã xếp nhóm B hoặc người dùng duyệt ở nhóm C. Ghi `docker system df` trước/sau. Docker.raw có thể không tự co: ghi trong báo cáo để người dùng vào Docker Desktop → Settings → Resources → giảm "Virtual disk limit" hoặc Troubleshoot → "Clean / Purge data" nếu không còn image nào cần (người dùng tự làm).
2. **Cache model:** `hf cache delete` (hoặc `rm -rf ~/.cache/huggingface/hub/models--<org>--<name>`) cho từng repo đã chứng minh thuộc ZAIC và không dự án khác dùng; `~/.cache/huggingface/xet` nếu chỉ chứa chunk của các repo đó (không chắc thì nhóm C); `~/.cache/mlx*`, `~/.cache/torch/kernels` của model ZAIC. Cache chung pip/uv/conda chỉ khi đã duyệt (`pip cache purge`, `uv cache clean`, `conda clean -a -y`).
3. **Venv ngoài repo của ZAIC:** `~/.kaggle-venv`, conda env ZAIC (`conda env remove -n <env>`).
4. **Worktree ngoài repo:** `~/.codex/worktrees/*/zaic` của repo zaic: `git -C ~/Documents/ChatGPT/zaic worktree remove --force <dir>` (đã push ở Pha 2, được phép `--force` vì phần còn lại chỉ là nhóm B), rồi `rm -rf` thư mục cha nếu rỗng. Clone zaic ở chỗ khác: `rm -rf`.
5. **File ZAIC ngoài repo:** `~/Downloads/train+public_test`, archive/output Kaggle, submission, tar trùng hash ở Downloads/Desktop/Documents/tmp, mục ZAIC trong `~/.Trash` (xoá từng mục, không đổ cả Thùng rác). Bản tar cuối local chỉ khi đã duyệt. File Drive đang cache local: `fileproviderctl evict` nếu người dùng duyệt, không bao giờ `rm`.
6. **Cuối cùng, repo zaic:** copy `$CL/actions.tsv` và báo cáo tạm vào `$CL` (đã nằm ngoài repo), kiểm lại Pha 3 bước 1 lần nữa (`git fetch` + mọi nhánh 0 commit chưa push), rồi `git worktree prune` và `rm -rf ~/Documents/ChatGPT/zaic`. Nếu macOS chặn xoá một số file (quyền, file đang mở), ghi lại và tiếp tục phần còn lại.

## 8. Pha 5: báo cáo

1. `df -h /System/Volumes/Data > $CL/after.txt`; `tmutil listlocalsnapshots /` (nếu còn snapshot giữ chỗ, ghi rằng dung lượng sẽ trả về khi macOS dọn snapshot hoặc sau khởi động lại; không tự xoá snapshot).
2. `$CL/REPORT.md` (≤ 80 dòng): trống trước → sau (GiB); GB giải phóng theo nhóm; top 10 mục lớn nhất đã xoá; nhánh/commit/tag đã push và link `https://github.com/ntbaoheyhey/zaic-2026-lifemate/tree/archive/zaic-2026-final`; tar cuối (MD5, link Drive, còn hay đã xoá local); thứ còn lại trên máy liên quan ZAIC và lý do (nhóm C người dùng chưa duyệt, credential Kaggle, file bị chặn); việc người dùng tự làm (Docker Desktop disk, snapshot, Drive); bảng "ngoài dự án, chỉ đo".
3. Cập nhật `docs/cleanup/REPORT.md` lên nhánh `archive/zaic-2026-final` bằng một clone nông tạm trong `$CL` (commit + push + xoá clone), để báo cáo cũng nằm trên GitHub.
4. Báo trong chat (≤ 20 dòng): trống trước → sau, 5 nhóm giải phóng nhiều nhất, link nhánh archive, tar cuối và Drive, những gì còn lại kèm lý do, đường dẫn `~/zaic-cleanup-2026-11-17/REPORT.md` (người dùng tự xoá thư mục này khi không cần).
