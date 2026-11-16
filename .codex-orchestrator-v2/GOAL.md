# GOAL v2 — LifeMate — freeze 16/11/2026 (giờ Việt Nam)

Kiểm thực tế 03/11/2026 trong /Users/bao/Documents/ChatGPT/zaic; nguồn: state, HANDOFF, journal,
research/lifemate/g1-recheck.json và research/lifemate/orchestrator-v2-preflight.json.
Mỗi vai là một codex exec mới; bộ nhớ ở đĩa. Đọc GOAL này, AGENTS, HANDOFF, state trước khi làm.
State v2: .codex-orchestrator-v2/. Lượt1 .codex-orchestrator/ chỉ để đọc lịch sử, tuyệt đối không sửa.

## 0. Ủy quyền và quyết định người dùng

- Người dùng yêu cầu RESUME tự động ngày02/11 buổi tối, cập nhật nhánh/PR trong prompt mới ngày03/11.
  Mỗi vai Planner/Worker/Verifier/Auditor do orchestrator gọi tuần tự bằng codex exec là hợp lệ.
  Worker không gọi Codex/subagent/helper/AI khác. Phiên chuẩn bị chỉ init/test bằng codex giả;
  chỉ người dùng khởi orchestrator thật từ Terminal. Không tự chạy thêm orchestrator.
- Thứ tự chỉ thị: GOAL v2 > research/lifemate/codex-cli-resume-prompt.md > v3 > v2.1.
  Luật thi/held-out không được nới; chỉ thị người dùng mới nhất vẫn cao nhất.
- ASR train T009 đã được người dùng CHẤP NHẬN: việc in transcript trước đây là lỗi vệ sinh log,
  không phải vi phạm luật thi. KHÔNG chạy lại ASR, KHÔNG block G3/P5 vì lý do này.
  Giữ lịch sử v1 (kể cả verdict BLOCKED); quyết định hiện tại thay blocker đó. Từ nay chỉ in aggregate.
- Người dùng đã rút ý bỏ hết giới hạn. Toàn bộ guardrail mục3 vẫn có hiệu lực.
- Nhánh làm việc codex/lifemate-autopilot; một draft PR mới vào main, số/URL xem HANDOFF và state.pr.
  PR cũ đã MERGED vào main lúc02/11 23:54:07 VN; chỉ là lịch sử. Nhánh baseline không còn trên remote.
  Không merge main, force-push hay tự rebase/rewrite lịch sử. Người dùng đã tự rebase/push nhánh mới.
- Ngoại lệ plateau cụ thể của v2: mở lại CHỈ L3 và L4, mỗi cái một yếu tố trên152 dev-A so với C1.
  Giữ nguyên lịch sử3 discard,3/10 vòng mới,1/4 latency; reserve các vòng mới trước launch, vẫn<=10/4.
  Không reset counter để tránh plateau, không mở lại E2n/E3n/E9/E10 hoặc thêm vòng P2 tùy ý.
  L3 và L4 được đánh giá độc lập trên C1; không bật đồng thời hai flag chưa có phép thử một yếu tố.
- Không có điểm dừng hỏi người. Việc cấm thì skip và ghi lý do; thiếu Kaggle thì chuẩn bị đủ tài liệu,
  ghi Việc người dùng làm sau và tiếp công việc độc lập. Không nhận test/replay là model quality.
- STOP của v2 là .codex-orchestrator-v2/STOP; dừng/pause của người dùng phải được tôn trọng.
  Không tạo automation/heartbeat/checkpoint/backup định kỳ; orchestrator được người dùng khởi riêng.

## 1. Trạng thái đã kiểm

Dataset /Users/bao/Downloads/train+public_test; Python .venv-full/bin/python; Ruff .venv/bin/ruff.
Split SHA256 5ebddbe4a99ba835766e06f1e033cc9df36d14ed19624f409bd2d8af9b96cfa4 bất biến.
Dev-A152; dev-B80. Allowlist configs/models.json; không thêm model/data hoặc download weights mới.
Worktree lúc bắt đầu sạch trên nhánh mới; chỉ hai commit bàn giao rebase chưa có trên main.
235 unittest PASS/no skips lúc preflight; Ruff HEAD ban đầu fail ở orchestrator vừa merge.
Phiên chuẩn bị sửa lint/format, PR routing và verifier; kết quả cuối xem report/commit/HANDOFF.

| Run | Điểm / delta | Timeout; P95 giây | Kết luận |
|---|---|---|---|
| G0 baseline dev-A gold |16.217105|12;30.0255|G0 PASS/reference|
| E0 do-nothing |7.236842|—|reference|
| C1 native E1 dev-A gold |29.088346; +12.871241,CI[7.192552,18.834743]|9;30.0214|best theo v3|
| E2/E3 baseline |16.217105;delta0|15/15|discard,không chạy lại|
| L1 compact spec |26.296992;delta-2.791353|6;29.7091|discard(non-inferiority)|
| E2n native |29.088346;delta0,CI[0,0]|8;30.0123|discard;activation0|
| E3n native |29.910714;delta+0.822368,CI[0,1.842105]|5;28.0837|discard(gain fail)|
| E9/E10 |không inference sau plateau|—|skip;code/test có,flags OFF|
| G1 dev-B baseline |24.518939|2;27.8943|80/80 complete|
| G1 dev-B C1 |31.500000;delta+6.981061,CI[-1.352746,15.299053]|4;29.3970|G1 FAIL latency|

G1 recheck xác nhận mọi tiêu chí điểm v3§7.3 PASS, nhưng guard dev-B FAIL cả timeouts4>2
và P9529.3970>27.8943+1=28.8943. 28.9 là ngưỡng cho phép, không phải P95 control.
PASS của orchestrator v1 là hoàn thành task quyết định, không phải scientific gate PASS.
Không rerun dev-B cùng cấu hình. C1 là best làm việc có risk; CLI vẫn baseline cho tới G1 thật.
Đây là gold train-proxy/M3; không phải official score/audio/CUDA quality.

G2: control G2-control-dev-A-audio-01 đã exit0 lúc02/11 23:05:46 VN;152 prediction+152 trace,
534 audio,IDs/call-count/source/model/data/runtime hashes khớp. PID70042/70043(start22:39:21) vắng.
Không job model thật chạy ở preflight. KHÔNG resume/rerun control hoàn tất. Còn score+journal control,
E7 C1 live-audio, E8 audit và G2. Giữ outputs/g2-source-01 bất biến; lệnh kế hoạch ở g2-audio-plan-01.json.

T009 ASR:1080 nguồn/3516 audio hoàn tất,hashes vẫn khớp;không chạy lại.
G3/T017 đã có: slot train1026 giữ129,loss-heldout54 giữ4;ASR variants197+5 examples;
gold exports3370+182/native;gold+ASR causal/leakage audits PASS;metadata overlap0;
render native flagsOFF khớp G1(2160 message arrays);combined train tokensP50=5495/P95=8072/max=9603.
Bundle outputs/p4-g3-bundle-01:cap8072(train-only P95);ready3389 train+162 loss-heldout;
whole-example drop178+25;completion loss excludes padding. Hashes4 output+10 input+3 source verified.
G3 CHƯA CHỐT: thiếu research/lifemate/p4-g3.json,aggregate journal/decision,final state/HANDOFF/commit.
Các intermediate remaining fields cũ không chứng minh phải chạy lại artifacts; reconcile với bundle cuối.

T012 trainer CPU đã xong:custom exclusive-end loss,checkpoint optimizer/RNG/cursor,resume bit-identical;
real runner/provenance,BF16/memory,smoke50/train/G4 chưa xong. Không task lặp hoàn thiện thư viện trainer.
T014 CUDA prep đã xong:outputs/cuda-latency-c1-06,229 hashed files,watchdog30s;CPU stall30.003055s.
Notebook/docs sẵn;chưa CUDA measurement. Reuse nếu best/provenance không đổi, rebuild nếu best đổi.

Ngân sách live: dev-B2/6(historical1+G1pair1),validation0/2;P2 cũ3,v3 mới3/10;
latency1/4;consecutive discards3 lịch sử. G1 pair=1 use,journal đủ từng member;cặp khác tính mỗi run.

## 2. Tiêu chí hoàn thành (hạn VN, có bằng chứng kiểm được)

1. **G1/Track L — mở ngay03/11,chốt trước05/11 23:59:** nhận recheck CPU đã có,ghi FAIL/risk;
   giữ C1 best làm việc,CLI baseline. L3 chặn call lặp và L4 dừng mềm theo thời gian,mỗi run152 dev-A,
   một yếu tố so C1;flags có test trước launch. Evaluate+bootstrap1000+gate latency v3+legacy+keep/discard.
   Không chạy lại dev-B cấu hình cũ;CLI chỉ đổi khi cấu hình qua G1 thật và có test.
2. **G3 —06/11 23:59:** reuse T009/T017,final provenance/slot/variants/leakage/token/loss/render audit,
   research/lifemate/p4-g3.json, journal, commit. Không ASR rerun; G1 cần đã chốt,không cần PASS để vào P5.
3. **G2 —06/11 23:59:** score control hoàn tất;E7 C1 audio cùng152 IDs;E8 tách gold-absent/asr-lost;
   E11 chỉ nếu evidence nhóm số/ngày/tiền cho phép. G2 quyết định từ gain/CI,>=60%gold,latency cảASR.
   Nếu L đổi best thì bảo đảm final candidate có audio/gold/control cùng config trước dùng G2 cho G5.
4. **P5/G4 —10/11 23:59:** runner/train provenance,LoRA smoke50,memory/loss/timing thật,train đêm detached;
   G3 hợp lệ và render khớp best,train-only;đánh giá dev-A gold+audio,G4;dev-B chỉ sau các tiêu chí khác,
   reserve trước và theo ngân sách. Tối đa3 lần chỉnh;không qua thì giữ bản không fine-tune và đi tiếp.
5. **CUDA —12/11 23:59:** bundle best cuối,watchdog30s,parity/notebook/hướng dẫn Kaggle1trang;
   không duplicate T014 nếu config không đổi. Thiếu measurement thì chuẩn bị đầy đủ cho user,không tự chạy cloud.
   G5 vẫn cần measured CUDA P95<=25s,timeouts<=2%,GPU ghi rõ;không suy CUDA từ M3.
6. **G5 —không trước13/11 00:00,quyết định13/11:** <=2 eligible candidates qua G2(và G4 nếu adapter);
   mỗi candidate đúng1 validation audio,reserve/journal,tensor thậtLLM<5B/tổng<6B,không tune sau xem.
   Nếu thiếu cổng/CUDA thì record G5 not-passed và skip validation còn chưa hợp lệ,không đốt ngân sách;
   tiếp bundle với caveat rõ. Không bao giờ giả lập scientific gate PASS chỉ để thoát task.
7. **Bundle/báo cáo —15/11 23:59:** bundle/Docker/entrypoint/checklist theo BTC hiện có,báo cáo đầy đủ
   kể cả kết quả âm/cổng chưa qua/việc user làm,cập nhật draft PR hiện tại vào main;không nộp,không merge.
8. **Luôn luôn:** test+Ruff xanh trên HEAD đã push,journal mỗi run,state atomic,HANDOFF<=150 dòng;
   source đang chạy immutable,1job/Mac,giữ mọi output,counter và chỉ thị người dùng. Freeze16/11 00:00.

Tới hạn: freeze best,ghi unmet gates và chuyển việc tiếp theo. Đóng task bằng quyết định có bằng chứng
(keep/discard/skip vì giới hạn) không đồng nghĩa mọi cổng khoa học đã PASS.

## 3. Guardrail an toàn (không bao giờ vượt)

- **Luật thi:** agent không nhận `label`, `final_state`, file `*_environment/`; một ToolEnv mỗi mẫu, không chạy nhiều
  phương án trên cùng mẫu rồi chọn; không gán nhãn bằng người/model; không API ngoài lúc inference;
  LLM < 5B, tổng < 6B (declared + tensor thật); training/few-shot/trajectory **chỉ** từ partition train gốc;
  `splits.json` bất biến; không hard-code tên app/tool/ID/argument của dev (`tests/test_no_dev_leak.py` luôn xanh);
  model/dữ liệu ngoài phải trước 26/10/2026 và có trong `configs/models.json`. Tài liệu BTC chặt hơn thì theo BTC.
- **Held-out:** dev-B tối đa 6 (đang 2; đọc số live trong state), đặt chỗ + journal **trước** khi chạy; validation tối đa 2 ứng viên × 1 lần,
  chỉ từ G5. Verifier/Auditor không bao giờ chạy held-out.
- **Tiền/tài khoản:** không chi tiền, không tải model/dataset mới, không chạy Kaggle/cloud bằng tài khoản người dùng
  khi chưa được cho phép, không nộp bài, không đăng gì công khai, repo giữ private.
- **Git:** chỉ `codex/lifemate-autopilot`; không merge vào main, không force-push, không rewrite history;
  không commit data/audio/weights/trace thô/secret; commit sau mỗi bước, push.
- **Mac:** chỉ **một** job model/GPU (inference, ASR, training) tại một thời điểm; kiểm PID + command + start time.
  Job dài chạy detached (`scripts/launch_job.py`/`detach_job.py`, `--resume`), Worker báo `WAITING` rồi thoát;
  không sửa source/provenance mà job đang dùng; không kill job mình không khởi.
- **Máy dùng chung với Taskbar Hero:** chỉ dùng cổng 8700–8799 nếu cần server; không đụng `/Users/bao/taskbar-hero`;
  không `pkill python3`/`pkill codex`.
- Bảo toàn output cũ và kết quả âm; không suy CUDA/A30 từ M3; unit test/replay/smoke không phải bằng chứng chất lượng.

## 4. Cách làm việc trong orchestrator

- Mỗi task <2h. Job dài: preflight+provenance+reserve+launch detached → WAITING(recheck_after_s),thoát.
  Resume chỉ khi PID/command/start và fingerprint khớp;job complete thì chấm,không chạy lại.
- CPU code/tests/audits được làm trong lúc1job model chạy;src đang dùng phải immutable.
  Chuẩn bị patch ngoài source khi cần,áp dụng sau job exit và kiểm lại provenance.
- Mọi follow-up/gap có goal_link tới criterion ở mục2;không duplicate task/artifact đã xong.
- Acceptance thí nghiệm là “đã chạy,đã chấm,quyết định keep/discard đã ghi”. DISCARD vẫn PASS task.
  Verifier chỉ FAIL khi evidence thiếu/sai hoặc vi phạm guardrail hiện hành;không FAIL vì điểm thấp.
  Không block lần nữa vì log T009 đã được user chấp nhận;không sửa/xóa lịch sử v1.
- Giữ scientific gate passed=false nếu thật sự fail. Task hợp lệ skip vì deadline/budget/unavailable
  phải có report/lý do/next permitted action;không dùng BLOCKED làm checkpoint xin approval.
- L3/L4 dùng ngưỡng latency v3: guard timeouts<=control,P95<=control+1;
  gain thông thường hoặc CI lower>-1 và timeout giảm>=3 hoặc P95 giảm>=2s;empty không giảm quá2.
- Budget reserve trước model run;dev-B và validation không dùng cho Verifier/Auditor.
  Kiểm counters live,không tin con số snapshot;giữ metadata access tách khỏi eval.
- Nhật ký1 aggregate/run,không overwrite. Diagnostic stdout<=40 dòng,log tail5,raw chi tiết local gitignored.
- Full unittest: LIFEMATE_DATA_ROOT='/Users/bao/Downloads/train+public_test' .venv-full/bin/python -m unittest discover -s tests
- Ruff: .venv/bin/ruff check . ; .venv/bin/ruff format --check .
- Context:save HANDOFF trước native compaction;threshold180880 đã ghi;không app-server mới/sửa history.
- State queue job có id/command/reason/conditions;follow-up phải implement+test flags trước launch.
- Không mở PR thứ hai;reconcile state.pr với gh pr list --head codex/lifemate-autopilot --base main.
