# HANDOFF — 2026-11-03T00:44:38+07:00; orchestrator v2 READY, chưa khởi chạy
## Chỉ thị hiện hành và Git
Nguồn mới: research/lifemate/codex-orchestrator-v2-prompt.md (bản user03/11),GOAL .codex-orchestrator-v2/GOAL.md.
GOALv2 > codex-cli-resume-prompt.md > mega-prompt-v3.md > v2.1;luật thi/held-out giữ nguyên.
Nhánh codex/lifemate-autopilot;draft PR #7 vào main: https://github.com/ntbaoheyhey/zaic-2026-lifemate/pull/7;không merge.
PR lịch sử đã MERGED vào main02/11 23:54:07 VN;user tự rebase/push nhánh mới;blocker remote cũ đã hết.
Không merge main/force-push/rewrite history/chi tiền/thêm model-data;không submit contest portal.
User cho orchestrator gọi tuần tự codex exec;Worker không gọi Codex/subagent/helper/AI khác.
Phiên này chỉ chuẩn bị:init/fake tests/CPU audits;không job model,không real codex exec/real orchestrator run.
Người dùng tự chạy dòng2 .codex-orchestrator-v2/src/RUN.txt trong Terminal;không launch trong chat.
## V2 đã chuẩn bị
14 task pending,runs0,audits0,không lock;GOAL/seed/RUN/script/test nằm trong .codex-orchestrator-v2/src.
Runtime GOAL đã copy ở .codex-orchestrator-v2/GOAL.md;queue dependencies và G5 not_before đã verify.
Thư mục v2 excluded bằng .git/info/exclude;không commit. Lượt1 .codex-orchestrator/1015 file byte-identical.
Script tools/codex-orchestrator có capacity fix;đã sửa Ruff/format,PR routing,verifier discard semantics.
Test fake dùng CODEX_BIN tuyệt đối tới codex giả,không gọi agent thật;32 passed,0 failed.
Full235 unittest PASS/no skips;Ruff check PASS,format112 PASS;code src/lifemate không đổi.
Evidence orchestrator-v2-preparation.json và orchestrator-v2-preflight.json trongresearch/lifemate;prepcommit242ed47 đãpush.
Logs outputs/logs/orchestrator-v2-{fake-tests-01,unittest-final-01,ruff-final-01,format-final-01}.log.
Journal G1-recheck-v2-01 + ORCH-v2-preparation-01 appended;không sửa dòng cũ.
## Best và G1
C1=native E1,Qwen3.5-4B MLX4bit,ASR Qwen3-ASR-0.6B8bit,flagsOFF,không adapter.
Dev-A gold29.0883458647;delta+12.8712406015 vsG0=16.2171052632;CI[7.1925516917,18.8347431078].
C1 timeout9,P9530.0214;G0 timeout12,P9530.0255;rare22.8 vs27.0/25 mẫu;CLI baseline giữ.
G1 CPU recheck từ metrics/hashes cũ:research/lifemate/g1-recheck.json;legacy gate giữ nguyên.
80 paired dev-B:baseline24.5189393939,C1=31.5,delta+6.9810606061,CI[-1.352746,15.299053].
Mọi tiêu chí điểm v3§7.3 PASS;G1 FAIL guard latency:timeouts4>2 vàP9529.3970>27.8943+1=28.8943.
28.8943 là ngưỡng cho phép,không phải P95 baseline. PASS task T008 không phải PASS scientific G1.
Không rerun dev-B cùng config;C1 best làm việc có risk. Chỉ đổi CLI default sau cấu hình qua G1 thật.
Gold train proxy/M3 chỉ là evidence đã đo,không official/audio/CUDA quality;G5 chưa qua.
## G2 control hoàn tất,không còn job model
PID70042/70043(start02/11 22:39:21 VN) vắng;state.last_job exit0 lúc23:05:46,1584.681s.
G2-control-dev-A-audio-01 complete152 predictions+152 traces/534 ASR;IDs,actual-call counts match.
13 source+7 scripts+21 model+4 data+53 runtime hashes và13 snapshot source hashes khớp.
Artifacts outputs/g2-control-dev-a-audio-01.{jsonl,traces.jsonl,run.json,asr.json} giữ nguyên.
Worker/supervisor logs outputs/logs/g2-control-dev-a-audio-01-{worker,supervisor}.log;chỉtail5.
Không resume/rerun control hoàn tất. Còn score+journal completion,E7 native audio,E8 vàquyết địnhG2.
Lệnh E7/control trong research/lifemate/g2-audio-plan-01.json;provenance outputs/g2-audio-provenance-01.json.
Snapshot outputs/g2-source-01 IMMUTABLE qua candidate+analysis;source/config/model/data giống plan.
E7 cùng152 dev-A/controlaudio,ASR current/history tính cả trong30s,ghi riêngASR;E11 conditional từE8.
## P2 cũ và ngoại lệ L3/L4 mới
E2/E3 baseline discard(delta0);không chạy lại. L1 discard26.296992,delta-2.791353,CI[-7.470969,1.894632].
E2n discard29.088346,delta0,activation0,timeout8,P9530.0123. E3n discard29.910714,delta0.822368,CI[0,1.842105].
E3n timeout5,P9528.0837,activation16;gainFAIL. L1/E2n/E3n=3discards,plateau lịch sử vẫn giữ.
E9/E10 code/test đã xong,smoke/full skip theo plateau;flagsOFF;không gán chất lượng cho skip.
V2 user mở CHỈ L3(chặn lặp) vàL4(dừng mềm),mỗi cái1yếu tố/152dev-A soC1;không stack flags chưa đo.
Counters lịch sử không reset;reserve mới trước launch,vẫnP2<=10/latency<=4;không mở lại vòng khác.
## ASR T009 được chấp nhận;G3/T017 còn chốt cuối
T009 completed1080 sources/3516audio;3artifact hashes vẫn khớp;ASR657.932s,exit0 lúc02/11 21:13:58.
User chấp nhận transcript printing cũ là lỗi vệ sinh log,không vi phạm luật thi;không ASR rerun/không blockG3/P5.
V1 verdict/history giữ nguyên;override hiện hành state.t009_acceptance_override,t009_safety_blocker.active=false.
Original train1081 bỏ1near-duplicate bằngmetadata:1026train+54loss-heldout;train-only,không tuneheld-out labels.
T017 slot reports có:train129/1026 eligible,heldout4/54;gold-present393+19,lostASR162+10,gold-absent2150+118.
ASR variants197train+5heldout examples;gold3370+182/native;gold+ASR causal audit PASS;overlapmetadata0.
Render nativeflagsOFF khớpG1:2160messagearrays;khôngmodelgeneration. Gold replay1080sources/2472calls đã có.
Bundle outputs/p4-g3-bundle-01 verified4output+10input+3sourcehashes;combinedtrain3567,heldout187examples.
Train total tokensP50=5495,P95=8072,max9603;cap8072 từtrain-only;ready3389+162,whole-exampledrop178+25.
Loss exclusive-end/padding0;checkpoint/trainloader cótest. Reports outputs/p4-g3-{gold-audit,asr-audit,metadata-parity}-01.json.
G3 chưaPASS:thiếu final research/lifemate/p4-g3.json,journal/state/HANDOFF commit;reconcile intermediate remaining cũ.
Không duplicate ASR/exports nếu provenance còn khớp. Nếu bestflags đổi,sửa render trướcP5 đúng config.
## P5 và CUDA
T012 trainer CPU xong:exclusive-end loss,Adam/RNG/cursor checkpoint,overlap guards,resume bit-identical.
Report p5-completion-trainer-02.json;staticLoRA rank16/alpha32,124modules/16layers,16,232,448adapter params.
Còn realrunner/provenance/BF16memory,smoke50,trainđêm,gold+audioeval/G4;G3PASS+G1đãchốt là điều kiện.
G4<=3lần chỉnh,khôngqua giữ non-finetuned. Dev-B ngoàiG1pair tính từngrun,reserve/journal trước.
T014 bundle outputs/cuda-latency-c1-06:229hashedfiles,20/20audits,watchdog30s CPUstall30.003055s.
Docs/notebook Kaggle sẵn;chưaCUDAmodelrun. Reuse nếubestkhôngđổi,rebuildfreshnếuđổi;khôngoverwrite.
G5 đòi realCUDA P95<=25s,timeouts<=2%,parity,tensorLLM<5B/tổng<6B;không suy tốc độ từM3.
## Hàng đợi job và lịch VN
V2T001 startup,T002 G1receipt,T003 G2controlscore/E7/E8,T004 G3final,T005/T006 L3code/run,T007/T008 L4code/run.
T009 reconcile best/audio/G3render,T010 smoke50,T011train/G4,T012finalCUDA,T013G5,T014bundle/report/draftPR.
Runtime queue .codex-orchestrator-v2/queue.json read-only choWorkers;state.orchestrator_v2_queue cósummary.
Modelqueue outputs/autopilot-state.queue giữ command/reason/conditions;E7planned,không launch trong prep.
03/11 mởL;05/11 G1/Lchốt;06/11G2/G3;06–09/11LoRA;10/11G4;11–12/11CUDA;13/11G5;15/11bundle;freeze16/11.
T013not_before=2026-11-13T00:00:00+07:00;STOP_AT=2026-11-16T00:00:00+07:00 trongRUN.txt.
Tới hạnfreeze best vàtiếp việc khác;missinggate=false,khôngclaimPASS. ThiếuCUDA/eligibility thìskipvalidation,caveatbundle.
## Ngân sách và kỷ luật
Dev-B2/6(historical1+G1pair1),validation0/2;P2cũ3,v3mới3/10,latency1/4,discards3;prep khôngcharge.
MộtToolEnv/sample,actualcalls giữ đủ;agent input khônglabels/final_state/hiddenenv;train-onlylearning.
Data/audio/weights/rawoutputs gitignored;chỉaggregate journal research/lifemate/experiments.jsonl exempted.
Diagnostic<=40lines,logtail5. Mộtpreflightschemadiagnostic in audio-path keys(khôngtranscript);đãchuyển aggregate-only.
Automation30phút PAUSED;khôngtimer/heartbeat/backupđịnhkỳ mới;bỏstaledeliveries;saveatomic sau bước xong.
Test LIFEMATE_DATA_ROOT='/Users/bao/Downloads/train+public_test' .venv-full/bin/python -m unittest discover -s tests.
Ruff .venv/bin/ruff check . và .venv/bin/ruff format --check .;không commitcode lỗi.
## Compaction
CLI0.166.0;observedcontext258400;configuredthreshold180880 scope total,runtime chưa xác minh.
Receipt ~/.codex/handoffs/context-compact/config-20261101T170809-4f639e30.json;saveHANDOFF trước nativecompaction.
Không app-server mới/sửa history;savefile không phải compaction. PromptCLI hash a274f8524abfd708ec360846f0f58db909e75855e52084baeb7acbd403e3d77f giữ.
## Việc người dùng làm sau
Chạy .codex-orchestrator-v2/src/RUN.txt dòng2 trongTerminal khi muốn bắtđầu;v2chưa chạy.
Kaggle:manualprivate upload bundle/notebook,onefreeGPU,setup pinnedweights rồi InternetOFF;docs/kaggle-latency.md.
Downloadprivate summary/plan/run/predictions/traces/.watchdog/package list;khôngrerun unresolvedIDs;chưacloudrun ở đây.
## Đã bỏ qua vì vượt giới hạn
E9/E10inference skip do plateau;khôngnewmodel/data,money,merge,force-push,submission. Validation vẫnlocked.
Giới hạn/negative scientific decision là kết quả task hợp lệ khi evidenceđủ;khôngcheckpoint xinapproval.
