# Review triển khai pipeline — 05/11/2026

**Cập nhật kết quả 06/11/2026:** G0 đạt; G1 v2 COMPLETE nhưng phép thay ASR2 bằng Gipformer không đạt cổng chất lượng. Điểm Main200/E5 trên dev-A 152 giảm 27,404971 → 19,323308. Giữ ASR2 cho cấu hình đã đo; xem [báo cáo G1](G1_ASR_RESULT_2026-11-06.md). Các trạng thái RUNNING bên dưới là lịch sử tại thời điểm launch.

## Quyết định

Đủ cơ sở **bắt đầu thử nghiệm từng bước**, chưa đủ cơ sở thay toàn bộ BEST hoặc hứa đạt 9x. Người dùng đã yêu cầu review và bắt đầu thực hiện. Nhánh độc lập `codex/pipeline-gipformer` tích hợp code P đến `2fdfe19`; không thay job, lịch, BEST hoặc worktree P/R.

Thứ tự: **G0 kiểm runtime → G1 đổi ASR trên agent cố định → G2 tiếp nhận retrieval đã được P xác nhận → G3 grounding/stopping tách arm → G5 coverage/curriculum do R phối hợp → đánh giá tương tác → artifact triển khai**. Các giai đoạn sau phụ thuộc kết quả giai đoạn trước.

## Những điều chỉnh sau review

1. **Gipformer là ứng viên, chưa là ASR thắng của pipeline.** WER 11,6721% tốt hơn ASR2 19,5275% trên cùng 350 audio, nhưng tập này đã dùng chọn epoch. G0 chỉ kiểm bảo toàn runtime; G1 mới kiểm điểm hành động. Không dùng G0 để tuyên bố tổng quát hóa.
2. **MMR đã có thêm kết quả:** P ghi gold +9,248; audio +5,860 trên Mac, CI audio [-0,061; 12,076], false-empty 10 so với 8. P đang xác nhận E5/MMR trên Kaggle. Không chạy trùng hoặc tự promote; ASR đầu tiên giữ E5/Main200 để tách yếu tố. Nếu MMR được giữ, tiếp theo đo đủ E5+ASR2, E5+Gipformer, MMR+ASR2, MMR+Gipformer cùng runtime.
3. **Không bật ledger, sửa argument, n-best và ASR mới đồng thời.** Chúng có thể thêm latency hoặc thay phân phối hành động. Giữ native protocol làm control; ledger chỉ là giả thuyết, không tự bảo đảm ngừng đúng.
4. **Sửa coverage trước tăng epoch.** Theo nguồn và quỹ đạo đầy đủ, kiểm các ví dụ quá context và ASR noise lệch no-call. R đang chuẩn bị recipe và pilot nên không tạo một job SFT cạnh tranh. Chọn checkpoint bằng agent score, không mặc định chọn checkpoint cuối.
5. **Giữ frozen split trong giai đoạn phát triển.** Pool 1.313 hoặc refit 1.545 vẫn là phương án giai đoạn cuối sau khi khóa recipe, không phải việc trộn dữ liệu ngay. Không dùng dev-B/validation để lựa chọn liên tục. Luật repo vẫn dành full training cho lệnh riêng “train full”; triển khai code và kiểm inference hiện tại không cần bước đó.

## G0 đã triển khai trong code

- `src/lifemate/gipformer_runtime.py`: nạp offline export v3, kiểm manifest được ghim từ bên ngoài và SHA từng file, strict state-dict, đếm đủ **69.651.511** tham số gồm CTC được giữ lại. Giữ fbank và greedy decoder của lúc chọn epoch; không cache feature giữa các mẫu.
- `src/lifemate/gipformer_asr.py` / `gipformer_worker.py`: IPC chỉ chứa đường dẫn audio, deadline và request ID. Torch2.8/cu128/k2 nằm trong Python riêng, không sửa Torch/Transformers của LLM. Linux parent-death signal đóng ASR khi watchdog giết worker chính. Mẫu rỗng không dùng gold thay thế; lỗi IPC không được trở thành transcript của mẫu sau.
- `scripts/cuda_audio.py`: chọn backend bằng settings, Qwen vẫn là mặc định. Một ToolEnv/mẫu và actual calls giữ nguyên. Gipformer không hỗ trợ contextual hints ở arm này; truyền hint sẽ bị từ chối rõ ràng.
- `scripts/submission_runtime.py`: khi ASR process hỏng, giữ kết quả/actual calls của mẫu đã xử lý và nạp lại worker trước mẫu tiếp theo. Không retry mẫu cũ. Chi phí nạp lại được báo riêng như control hiện hành.
- `scripts/cuda_warmup.py`: hỗ trợ silence warmup trả rỗng hợp lệ mà không cho phép real request dùng transcript rỗng.
- Bộ đếm VRAM tách process LLM/ASR và ghi rõ **không phải tổng VRAM**. Cổng triển khai cuối vẫn cần đo tổng thiết bị và A30 thật.

LLM Main thực tế + Gipformer = **4.608.917.047** tham số. Chưa thêm model phụ. Số này không thay cho audit artifact cuối.

## Notebook G0

Tên notebook: `[Notebook]ZAIC26_Gipformer_Runtime_G0`.

Tên dataset: `[Dataset]ZAIC26_Gipformer_Runtime_G0`.

Cả hai private và chia sẻ vào group **Zalo AI Challenge 2026**, ID 5572999 khi tạo. Dataset chỉ chứa code, cấu hình và source dependency; không chứa audio, nhãn, prediction hoặc weights mới. Dùng lại hai source đã được quyền truy cập: dataset ASR2 đã khóa và output Gipformer **version3**.

Một notebook, `MODE = "preflight"` chạy 4 audio gồm biên thời lượng; `MODE = "full"` chạy chính preflight đó rồi toàn bộ 350 audio. Đây là **kiểm inference, không phải fine-tune**. Decode mới phải khớp chính xác decode v3 đã lưu ở cả 350 audio; mismatch hoặc timeout chặn G1. Không sửa normalization để làm đẹp kết quả.

Pin manifest v3: `78f15a97203d06db55839497a0f3d8f38ffadad70976eade601e44b494106f02`.

Pin weights: `0e7c599ea34ae65095cc14c8e9dd494f216b9b529579ba62d24517dc714bd4cc`.

## Audit leakage cho G1

Đã kiểm metadata và byte audio local; không chấm prediction trên protected holdout:

| Phép kiểm | Kết quả |
|---|---:|
| ASR optimization train | 972 nguồn |
| ASR epoch-selection heldout | 108 nguồn |
| Original dev, chứa dev-A/dev-B | 232 nguồn |
| Train ASR ∩ dev theo source ID | 0 |
| Train ASR ∩ dev theo SHA audio yêu cầu/history | 0 |
| Train ASR ∩ dev theo normalized transcript yêu cầu cuối | 0 |
| ASR selection heldout ∩ dev theo SHA audio | 0 |
| Train ASR ∩ ASR selection heldout theo SHA audio | 0 |

Đây chưa phải audit semantic near-duplicate, speaker/session overlap hoặc mọi biến thể source-family. Không đổi split từ kết quả này. Bằng chứng private: `submission-work/gipformer-pipeline-20261105/leakage-audit.json`.

## Điều kiện G1 và bước sau

- Main200, E5 2048, tool catalog, controller, sample order, precision LLM, pip runtime và watchdog30 giữ cố định. Chạy cả control và candidate trong cùng notebook/môi trường đã ghim. Không dùng cached transcript thay cho live ASR khi báo latency.
- CPU2 với ToolEnv thật và preflight4 chạy trước full agent152. Nạp model và ABI được kiểm ngay startup; lỗi kỹ thuật chặn full.
- Chấm đủ ID, gồm timeout; score/state/call F1/false-empty/true-empty, nhóm history/ask/multi-intent/rare tool/số-giờ và latency. Một nhóm tốt không che regression nhóm khác. Cần evidence khi nhóm nhỏ, không tự đổi ngưỡng sau khi xem điểm.
- Bootstrap cặp theo nguồn; CI chứa0 là chưa đủ bằng chứng. Dev-A đã dùng nhiều nên ứng viên tốt cần xác nhận độc lập theo ngân sách P.
- Nếu G1 đạt mới xét nhận MMR và đo tương tác. Không tự động promote BEST hay tạo public submission từ một kết quả WER.

## Kiểm chứng triển khai

Các test mới kiểm checksum/export, IPC giữ đúng request, timeout và stale reply, silence/real-empty, parent-death cleanup Linux, reload worker giữ actual calls và tiếp tục mẫu kế tiếp. Cổng CUDA và điểm agent sẽ được ghi sau khi notebook thực sự hoàn tất; unit test CPU không thay thế các cổng này.

- Full suite với data BTC: **775 tests PASS**, không skip; log `submission-work/gipformer-integration-tests-v2.log`. Sau hai guard cuối (từ chối contextual hints ngay startup, đếm lỗi ASR khi worker hỏng), **28 focused tests PASS**, gồm hai test mới. Không cộng các lượt test trùng thành số case độc lập.
- Ruff check và format cho **11 file Python thay đổi: PASS**; `git diff --check`: PASS.
- Ruff rộng trên src/scripts/tests còn **6 lỗi có sẵn** trong 5 file không sửa: diagnostic_retrieval_v10.py, test_detach_job.py, test_paired_retrieval_audio.py, test_retrieval_submission_entrypoint.py, test_v7_audio_pair.py. Không tuyên bố lint toàn repo sạch.
- Lượt full đầu thất bại do đường dẫn gitdir của Windows không dùng được từ WSL, checkout CRLF làm đổi SHA fixture v8-r34, và một test spawn timeout. Đã sửa metadata worktree local, kiểm fixture đúng Git bytes, chạy lại các test liên quan rồi full suite. Không đổi rule/threshold để vượt test.
- Dataset code 344.218 bytes, ID **13107389**, private; IAM group Editor đã đọc lại xác nhận. Source-access của account chạy kiểm được chính manifest v3 và dataset train-ASR đã khóa trước launch.

## G0 hoàn tất — kiểm ngày 05/11/2026 lúc 17:56 VN

[Notebook G0](https://www.kaggle.com/code/nguynlthanhhuy/notebook-zaic26-gipformer-runtime-g0), **version1 COMPLETE**. Đã tải output nhỏ đúng version và tự so lại với bản decode v3 có SHA được ghim, không chỉ tin cờ `passed` trong summary.

- Preflight **4/4 PASS**; full parity **350/350 khớp từng chuỗi**, đủ 350 audio duy nhất, đúng thứ tự, **0 transcript rỗng**. Toàn bộ cờ mismatch khớp phép so độc lập.
- Manifest/config pin đều khớp gói đã chuẩn bị. Runtime đếm **69.651.511** tham số. Bản decode giữ nguyên nên surface WER của bộ này vẫn là **11,672052%**, không phải một lần đo tổng quát hóa mới.
- ASR qua IPC: mean **0,5522 giây/audio**, P95 **1,2656**, max **1,3588**; model load riêng **13,9177 giây**. Worker ASR peak allocated **0,4123 GiB**. Các số này chỉ thuộc ASR độc lập trong G0, không phải latency/VRAM của pipeline có LLM và không suy sang A30.
- Bằng chứng private và SHA các output: `submission-work/gipformer-pipeline-20261105/G0_RESULT.json`. Claim của job đã chuyển `done`.
- **G0 đạt; G1 chưa chạy.** Đủ điều kiện chuẩn bị paired agent evaluation với Main200/E5 cố định. Không promote BEST hoặc suy điểm hành động từ decode parity.

## G1 đã triển khai — chuẩn bị chạy ngày 05/11/2026

- Kế hoạch được khóa trước prediction trong [G1_ASR_EVALUATION_PLAN_2026-11-05.md](G1_ASR_EVALUATION_PLAN_2026-11-05.md). P đã giữ MMR tại `490bd06`; G1 vẫn dùng E5 lịch sử để tách yếu tố ASR. Không thay BEST/job của P.
- Đã lấy gói Main/E5 version1, đúng152 ID, bank E5 và measured runtime. Giữ byte agent/pipeline/prompt cũ; backend chỉ nhận backport dtype, không nhận thay đổi timeout của code mới hơn.
- `gipformer_package.py` và entrypoint xác minh native export, ghi đúng model/checkpoint và đủ69.651.511 tham số. Candidate không còn khai báo checkpoint Qwen ASR2. Hai arm có cùng code và LLM; ASR khác nhau, mỗi stage nạp worker riêng.
- `paired_asr_audio.py`: preflight4 cho cả hai trước full152; giữ thứ tự, watchdog30 và live current/history audio. `MODE` là lựa chọn duy nhất giữa preflight/full. Runtime, số tham số hoặc số ID sai chặn stage; không retry timeout.
- Gói mới chỉ chứa code/dependency source; dùng lại data và model private đã có. Tên `[Notebook]ZAIC26_ASR_Pair_G1` và `[Dataset]ZAIC26_ASR_Pair_G1`, chia sẻ group5572999.
- Full suite với BTC data: **784 tests PASS**, không skip,310,216giây. Changed-file Ruff check/format: **8 Python files PASS**. CPU2 trên gói đóng băng đã PASS: một mẫu1audio, một mẫu2audio/history; mỗi mẫu1actual call và state hash hợp lệ. ASR/LLM CPU là stub, không phải đo chất lượng hay xác nhận CUDA.
- CPU2 đầu đã chặn vì stub thiếu khai báo native chat template; đã sửa stub và chạy lại. Chưa tốn GPU cho lỗi này. Chứng cứ riêng tư nằm trong `submission-work/gipformer-pipeline-20261105/`, không commit data/prediction/weights.

G1 đã gửi lúc **18:37 VN**, code `4b60c13`: [notebook](https://www.kaggle.com/code/thanhthanh0217/notebook-zaic26-asr-pair-g1) **version1 RUNNING** tại kiểm sau launch. Mode full, tự chặn full nếu một preflight thất bại; timeout job4giờ. Dataset ID13108813,380.197bytes code; notebook/dataset private và group Editor đã đọc lại xác nhận. Còn21,9092giờ GPU trước launch. Đây là trạng thái gửi/chạy, **chưa phải GPU preflight PASS hoặc điểm agent**. Không theo dõi tự động; lấy kết quả khi người dùng yêu cầu check.

## G1 v1 thất bại và sửa môi trường native — 05/11/2026

Kiểm tra terminal xác nhận **v1 ERROR**. ASR2 preflight4 đã qua4/4, không timeout hoặc execution error, P95=22,278959giây. Gipformer lỗi khởi động trước mẫu đầu với `ModuleNotFoundError: No module named 'torch'`. Cả hai full152 chưa chạy; không có điểm G1 hoặc kết luận chất lượng Gipformer. Đã lưu exact-version24artifact, giữ nguyên receipt v1 và cập nhật riêng claim của G1 sang failed.

`worker_settings` gọi `Path(python).resolve()` khiến symlink `native/bin/python` trỏ ra interpreter gốc, mất site-packages của virtualenv. Regression tạo virtualenv thật với Python symlink và module sentinel riêng: code cũ thất bại đúng lỗi mất module; bản sửa `Path(python).absolute()` chạy thành công. Không nạp model trong test.

Thêm kiểm tra native ABI qua **chính interpreter do worker_settings trả về**, trước khi bất kỳ arm nào nạp LLM/ASR. Kiểm tra Python3.11.14, virtualenv, Torch/torchaudio2.8.0+cu128, k2/kaldifeat đã ghim, CUDA cùng một GPU và import recipe; chỉ dùng một phép toán CUDA nhỏ, không nạp weights. Lưu JSON chẩn đoán và log kể cả khi thất bại. Test orchestration xác nhận lỗi ABI chặn cả hai model stage, hai preflight vẫn phải hoàn thành trước full152.

Kiểm tra gói mới xác nhận chỉ thay3file runtime: `gipformer_package.py`, `gipformer_abi_check.py`, `paired_asr_audio.py`. Model, data, thứ tự152ID,4preflight indices, E5/Main200, runtime và tiêu chí đánh giá giữ nguyên; các model source vẫn ghim version như v1. Archive code381.509bytes, SHA `7a50dce31fc364e0b29bf689061210b128bcd86dc5c08a2d0ef72c18a90e0c6f`.

Validation:9test tập trung PASS; packagedCPU2 PASS bằng ToolEnv thật và ASR/LLM stub;5file Python thay đổi PASS Ruff check/format. Full suite đầu786test có2lỗi startup timeout ở worker giả lập của test có sẵn. Cả2test chạy riêng lại PASS4,509giây, không sửa code/nới timeout. Full suite chạy lại **786test PASS, không skip,370,845giây**. Giữ cả log thất bại và log đạt; lỗi timing cục bộ không được bỏ qua. Native GPU ABI, preflight và điểm agent vẫn cần xác nhận trên phiên Kaggle mới.

Đã cập nhật dataset code hiện có, tải lại381.509bytes và đối chiếu đúng SHA trước push. Code `7fc83c4` đã gửi vào **cùng notebook G1, version2**, xác nhận **RUNNING lúc22:22 VN ngày05/11/2026**. Accountacc5 không có saved session hoạt động khác và còn21,5978giờ trước launch; claim mới atomic, claim v1 giữfailed. Notebook/dataset vẫn private, group5572999 Editor được đọc lại xác nhận. `MODE="full"`: native ABI → preflight4ASR2 → preflight4Gipformer → full152ASR2 → full152Gipformer. Đây là trạng thái launch, chưa xác nhận GPU ABI/preflight hoặc điểm agent. Để job chạy ngầm, chỉ kiểm khi người dùng yêu cầu; không thay BEST hoặc job P/R.

## G1 v2 hoàn tất — kết quả ngày 06/11/2026

Kaggle API xác nhận **version 2 COMPLETE**; đã thu và kiểm 37 artifact nhỏ đúng version. Native ABI PASS qua đúng interpreter của worker. Hai preflight 4 mẫu và hai full 152 mẫu đều hoàn tất. Bản sửa môi trường đã hoạt động; kết quả chất lượng dưới đây không phải lỗi khởi động.

- Điểm proxy có giữ timeout: **ASR2 27,404971 → Gipformer 19,323308**, chênh lệch **−8,081662 điểm**, bootstrap ghép cặp theo nguồn CI 95% **[−13,846648; −2,226008]**. Đủ 152 ID; 10 nguồn tăng, 26 giảm, 116 bằng điểm.
- State đúng **63 → 52/152**; mean call F1 **43,8518% → 39,0387%**; không gọi tool dù gold yêu cầu **8 → 10**. True-empty **6/11 → 6/11**, false-positive trên gold-empty **5 → 5**. Timeout **2 → 0**, execution error và replay/state/call chưa biết đều 0.
- P95 **27,730 → 22,598 giây**. Tốc độ tốt hơn không bù được phần giảm chất lượng theo cổng đã đăng ký. Task-signature có 152 nhóm đơn, nên CI thứ hai không phải bằng chứng độc lập. Các nhóm history, multi-call và rare-tool đều giảm điểm; nhóm nhỏ và nhiều so sánh còn bất định.
- WER hậu nghiệm trên **529 đoạn chung / 150 nguồn**: **21,0973% → 13,0400%**. Hai trace timeout thiếu transcript bị loại khỏi WER này nhưng vẫn ở điểm agent 152. Đây không phải bộ 350 audio chọn epoch. Demo lượt đầu giống nhau ở cả 150/150 nguồn có trace chung. Chữ hoa, biểu diễn số và độ tương thích với LLM chỉ là giả thuyết cần đo riêng.
- Replay CPU độc lập trên Windows/WSL khớp từng mẫu; sai khác tổng floating-point < 1e-12. Ba test bootstrap giải tích PASS. Chỉ bổ sung tài liệu sau các kiểm tra đó; không thay code hoặc lặp lại full suite 786 test.

**Quyết định:** G1 không đạt; không thay ASR2, không tự mở protected confirmation hay job GPU tiếp theo. Claim G1 v2 đã `done`, state và receipt kết quả đã lưu. BEST, công việc P/R và ngân sách protected holdout giữ nguyên. Thí nghiệm chỉ bác bỏ phép thay trực tiếp trong Main200/E5 đã khóa, không kết luận Gipformer kém hơn trong mọi cấu hình hoặc đã đo trên MMR. Chi tiết, subgroup và SHA tại [G1_ASR_RESULT_2026-11-06.md](G1_ASR_RESULT_2026-11-06.md).
