# Public test submissions — 04/11/2026

Bộ kit v3.2.0 có 634 mẫu. Các bản cũ được tạo bằng inference local; bản v7.3 được sinh trên Kaggle, không có
nhãn public, không tinh chỉnh theo prediction hoặc điểm public. Người dùng tự
upload; Codex không nộp bài trên portal.

| Bản | Cấu hình | Trạng thái | SHA-256 của submission.jsonl | Điểm public |
|---|---|---|---|---|
| v7-a-pub-asr2-trial-01 / PIPELINE-01 | C1+L3+E5+L5+ASR2 FP16, LLM gốc; Kaggle T4 | PASS 634/634; 59 timeout; 58 mẫu 0 call; 0 điền bổ sung; **chưa qua cổng timeout** | `1cb6394c4c8fb2270fc3c14da921dc20734579fe81c3d04b41eb8f47c91e1fea` | 22.59000 |
| pub-l5-01 | C1+L3+E5+L5: BEST chốt lúc bắt đầu; không sinh lượt mới khi còn dưới 3 giây | PASS 634/634; 5 timeout; 149 mẫu 0 call; 0 điền bổ sung | `21f0bf7c91620204302912781e83fa40b7e3b77e6353ce57d8615c6d0846b5a1` | 18.87000 |
| pub-c1-01 | C1+L3+E5: native, chặn call lặp, few-shot train gốc tối đa 2.048 token | PASS 634/634; 37 timeout; 0 điền bổ sung | `5951464a841d040e0fe7b74a4bce2bc0adc4ffed82348cd35d3f2babfcefa25b` | 18.86000 |
| pub-baseline-01 | Baseline JSON-action; không flag tùy chọn | Đã dừng theo người dùng ở 27/634; chưa có file nộp | Chưa có | |

Cấu hình chính dùng Qwen3.5-4B MLX 4-bit và Qwen3-ASR-0.6B MLX 8-bit live,
không adapter. E5 đã được giữ theo luật v4 trên dev-A gold: delta +2,295844
điểm so với C1+L3; CI95 [−3,992899; 8,222144], timeout 6→5. Đây là luật
delta ≥2, không phải bằng chứng tăng có ý nghĩa thống kê. Cấu hình được chốt
trước lượt public; không dùng public để điều chỉnh policy. CUDA chưa xác minh.

Các lượt dùng cùng model, ASR, tối đa 10 lượt, 256 token/lượt, context 16.384
token và ngân sách phối hợp 30 giây gồm ASR. Mỗi lượt dùng process public riêng,
một ToolEnv cho mỗi mẫu và giữ toàn bộ call thực tế. Bản pub-c1-01 dùng snapshot
`outputs/submissions/source-01`; pub-l5-01 dùng `outputs/submissions/source-02`
từ commit `9bd7c5f64d407c9b506b30e76d597477f9db4014`. Mỗi run hoàn tất
có một dòng journal và một summary; baseline dở giữ nguyên, không chạy lại.

Sau khi hoàn tất, file của mỗi bản nằm tại `outputs/submissions/<bản>/`:
`submission.jsonl`, `description.txt`, `description.vi.txt`, `summary.json`.
Các output này chỉ lưu local, không commit. Định dạng đã xác minh và lệnh
validator ở `docs/submission-format.md`.

Bản mới để người dùng tự nộp là **pub-l5-01**. Chọn **Public test data**
và **Based on small models (<6B)**. Gửi lại điểm public để ghi vào cột cuối.
Điểm chỉ được ghi nhận ở mức cấu hình, không chỉnh từng mẫu hoặc tạo dữ liệu
train. Phiên submission này không tự tạo thêm biến thể.

Người dùng xác nhận ngày 03/11: giới hạn SLM áp dụng là tổng inference <6B.
Tổng khai báo của pipeline là 5.597.873.664 tham số; audit tensor local cũng dưới 6B.
Bản pub-c1-01: P50 15,5176 s, P95 30,0243 s trên M3 Pro; ngân sách phối hợp 30 s.
37 timeout vẫn có prediction và hash thực tế; không chạy lại hoặc thay call.

Điểm 18.86000 của pub-c1-01 được ghi từ ảnh leaderboard do người dùng gửi,
thời điểm nộp 03/11/2026 13:11:11 (VN). Không thay đổi configuration hoặc prediction
sau khi xem điểm. Baseline đã dừng theo yêu cầu người dùng ở 27/634 mẫu;
không tạo file nộp và không tự tiếp tục. Output dở được giữ nguyên để kiểm provenance.

Bản pub-l5-01 hoàn tất ngày 04/11: validator PASS đủ 634 ID duy nhất, đúng thứ tự,
không điền mẫu thiếu và không có lỗi thực thi. Timeout giảm 37 xuống 5 so với
pub-c1-01; số mẫu không có call giữ nguyên 149. P50 15,6534 s,
P95 27,5898 s; tổng thời gian 2,9203 giờ.
Cả 19 call thực tế trong 4 mẫu timeout có call đều được giữ; một mẫu timeout
không có call. Không chạy lại hoặc chọn lại kết quả public.
L5 chỉ chặn bắt đầu lượt sinh mới khi còn dưới 3 giây. Cấu hình không fine-tune;
tổng khai báo 5.597.873.664, audit tensor kể cả phụ trợ lượng tử hóa 5.471.715.840.
Mô tả tiếng Anh 664 ký tự, tiếng Việt 572 ký tự. Điểm public người dùng báo: 18.87000.

Người dùng báo pub-l5-01 đạt 18.87000, nhóm SLM, nộp lúc 04/11/2026 02:08:29 (VN).
So với pub-c1-01 (18.86000), delta là +0,01000 điểm. Timeout giảm 37 xuống 5
nhưng điểm public gần như không đổi. Đây là ghi nhận cấp cấu hình; không dùng
điểm hoặc prediction public để chỉnh policy, tạo dữ liệu hay thay BEST.

PIPELINE-01: file mới đã kiểm tại `outputs/kaggle/v7-a-pub-asr2-trial-01/validated-submission/submission.jsonl`. So pub-l5-01: timeout +54 (5→59), 0 call −91 (149→58); không suy ra chất lượng từ các thống kê này. Không tuning public. Provenance, make_submission và validate đều PASS; chưa qua cổng timeout. Notebook tái chạy và Docker C còn thiếu; người dùng tự nộp portal.

Người dùng xác nhận qua ảnh leaderboard: PIPELINE-01 đạt **22.59000**, nhóm SLM, nộp lúc **04/11/2026 14:05:49 (VN)**. So pub-l5-01 (18.87000), tăng **+3.72000 điểm**. Ghi nhận cấp cấu hình; không tuning theo public hoặc thay BEST từ điểm này. Bản vẫn **chưa qua cổng timeout**.

| v16-pipeline03-package-01 | Exact package `cd468f2d` | Validated 634/634; zero fills; user upload pending | `4734d75925ac166c448e81eea0d5aee96c7e544732eee439d88cd6cc43a677fb` | Pending |

| v16-pipeline03-package-02 | Exact package `c34f9c4d` | Validated 634/634; zero fills; user-reported score on 08 Nov 2026; confirmation only | `1fd5a9faae01eed32fa7993b6b17adf06e46f6e1b8bdbb4fd6934104f557435f` | 29.68 (gap 0.00; S1 public gate PASS) |

| v17-c1-contact-ambiguity-01 | Clarify ambiguous contact recipients from actual search results; A152 32.531328 (+1.973684) | Validated 634/634; zero fills; user upload pending | `fbf1fa95f4fa110b140e8055a31fcf0dc8c9cd7833855786b0ca75b8336fde93` | Pending |

| v17-c19-partial-capability-01 | Handle each independent request clause with its available tools on C1; A152 33.847118 (+1.315789) | Validated 634/634; zero fills; user-reported submission; +0.13 vs prior public | `8d788f1ee4f7366d5238eded324591e6465459c87555aa6438c069a1bd6e35e8` | 29.81000 (user reported) |

| v18-w1-a050-01 | Fixed weight interpolation; C1+C19+ASR2 unchanged | 634/634,zero fills; A152 33.777673 | `71a24a6279abd8ce856e8d99de0f09b1d81b101e69637cc973e2051926cf4a04` | 31.51000 (user screenshot; a050 mapping explicitly confirmed) |

| v18-w1-a085-01 | Fixed weight interpolation; C1+C19+ASR2 unchanged | 634/634,zero fills; A152 34.168755 | `dd827a2b47d3bb6d06dac1267af39f281868ffcf84dcd34ea1403daa825c7f7c` | 30.10000 (user screenshot; a050 mapping explicitly confirmed) |

| v18-w1-a070-01 | Fixed weight interpolation; C1+C19+ASR2 unchanged | 634/634,zero fills; A152 33.960422 | `4372eaa55f078b5afb5465d204dcb65b7aa63d9306de0f49bfe5775831b763b7` | 30.10000 (user screenshot; a050 mapping explicitly confirmed) |

10Nov2026: W1-a050 is promoted to BEST after its A152 guard scores33.777673 with16 empty,3 T4 timeouts and zero execution errors;7 sources improve and8 regress versus C19. Public31.51000 remains the previously user-reported score. New validated634-row zero-fill probes a035 and a060 await user upload and scores. A035 guard35.093463 passes;13 public T4 timeouts are disclosed under the explicit direct-public v18.2 authorization. A060 has6 public timeouts and its A152 guard is running. Soup is not for submission because125 public outputs are empty. No new portal score is inferred.

| v18-w1-a035-01 | Fixed global interpolation; direct-public v18.2 probe | 634/634, zero fills; 13 T4 timeouts | `fac3e3e26674db9ffe8cdb082f3196f2a137428c3670f45fa2d70db176c3c066` | 32.65000 (user reported) |

| v18-w1-a060-01 | Fixed global interpolation; direct-public v18.2 probe | 634/634, zero fills; 6 T4 timeouts | `9e7f0ef018db49ec5347cf8462485663988124e4a086fe091a8d97e8d388afef` | 31.42000 (user reported) |

10Nov05:19 VN: User reported a035 public32.65000 and a06031.42000. A035 is promoted to BEST with public gain1.14 over a050 and A15235.093463 (+1.315789),12 empty,1 timeout,0 execution errors,5 improvements and3 regressions. The13 public T4 timeouts are reported under v18.2 direct-public authorization. A060 is not promoted. Exact a035 source files match the measured package and the Solution2 recipe is updated; weight slots remain unfilled.
