import json
import os
import subprocess
from pathlib import Path
from autopilot_state import append_experiment,locked,now,update_state
from lifemate.run_io import atomic_bytes
from render_fewshot_training import verify_paths

stamp=now();head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
report=json.loads(Path('outputs/v11-r41-mmr-render-cpu-01.json').read_text());audit=json.loads(Path('outputs/v11-r41-structured-action-audit-01.json').read_text())
verify_paths(report['input_sha256']);verify_paths(report['source_sha256']);verify_paths(audit['input_sha256'])
assert report['summary']['both_fit_sources']==13 and report['summary']['target_tokens_per_arm']==1502
finding={'id':'R11-0190','time':stamp,'claim':'R41 retainedMMR CPU rerender complete:13of15fixed sourcepairs fit8072 wholetrajectory cap;48pairs/1502supervisedtokens eacharm,identical initialprompts andsource exclusion,26historically novelE5callpairs. Prompttokens319630vs319973 remain unequal. Structured actions:12of13sequences differ,4onlyreordering;positionwise17same/9changedargument/9differenttool. No modelgain inferred;no finalSFTdataset,newGPUrun,orfulltraining. R31reviewproposal prepared;R1-R6 modelstages terminal at gates.','evidence':['outputs/v11-r41-mmr-render-cpu-01.json','outputs/v11-r41-structured-action-audit-01.json','research/lifemate/r11-r31-coverage-proposal.md'],'status':'confirmed'}
p=Path('research/lifemate/R-FINDINGS.jsonl')
with locked(p):
 assert finding['id'] not in {json.loads(l)['id'] for l in p.read_text().splitlines()}
 with p.open('a') as handle:
  handle.write(json.dumps(finding,ensure_ascii=False)+'\n');handle.flush();os.fsync(handle.fileno())
for job,path,reason in [('v11-r41-mmr-render-cpu-01','outputs/v11-r41-mmr-render-cpu-01.json','RetainedMMR13/15sourcepairs fit;48pairs/1502targettokens perarm. CPUfeasibility only;no training.'),('v11-r41-structured-action-audit-01','outputs/v11-r41-structured-action-audit-01.json','12/13changed sequences,4onlyreordering;structured action differences not evidence of learning or better semantics.')]:
 append_experiment('research/lifemate/experiments-train.jsonl',{'id':job,'time':stamp,'session':'R','partition':'train-cpu','commit':head,'decision':'proposal-ready-no-modelrun','reason':reason,'report':path})
proposal='''# R31 — đề xuất pilot đối chứng dữ liệu R3

Pilot R5 cố định đã hoàn tất: checkpoint 4 và 8 đều bằng main trên heldout150, Δ0, CI95[0;0]. Pilot chỉ có 8 update/32 microbatch/1.148 token học và không chứa target call R3 mới. Kết quả này chưa đo được tác dụng riêng của dữ liệu R3. Không kéo dài hay đổi recipe của run đã hoàn tất.

Nguồn: [Zelikman et al., STaR (2022)](https://arxiv.org/abs/2203.14465): “fine-tune on all the rationales that ultimately yielded correct answers”. Nguồn gợi ý học từ quỹ đạo thành công; không chứng minh mức tăng điểm hay tỉ lệ trộn cho LifeMate.

## Những gì đã kiểm bằng CPU

- R3 có 90 quỹ đạo chứa call không trùng dữ liệu E5 trước, từ 60 nguồn. Tất cả có đối chứng cùng nguồn, chế độ gold và số cặp học.
- Ghép thêm điều kiện cùng prompt đầu tiên và đúng tổng token học: còn 17 quỹ đạo/15 nguồn. Chọn một quỹ đạo mỗi nguồn bằng thứ tự hash cố định, không dùng điểm đánh giá.
- Render 15 cặp bằng đúng MMR hiện giữ (lambda 0,7, tối đa một demo empty, ngân sách few-shot 2.048, cap 8.072), loại nguyên cặp nếu một nhánh quá dài: còn **13 nguồn, 48 cặp và 1.502 token học mỗi nhánh**. Không lọt nguồn heldout hoặc tự làm demo.
- 12/13 chuỗi action khác đối chứng; 4 chỉ đổi thứ tự. Theo vị trí có 17 action giống, 9 khác argument và 9 khác tên tool. Đây là khác biệt cấu trúc, chưa chứng minh chất lượng tốt hơn.
- Prompt token là 319.630 và 319.973: lượng token học bằng nhau nhưng compute chưa bằng tuyệt đối. Con số 26 call không trùng chỉ so với corpus E5 lịch sử; chưa khẳng định novelty với toàn corpus MMR.

## Thiết kế cho một pilot mới, chưa chạy

Giữ nguyên block nguồn đã chọn, không lọc lại theo kết quả agent. Hai nhánh đều dùng main checkpoint-000200, cùng MMR, cùng seed, optimizer, LoRA, số update và lịch lấy mẫu. Phần main + R4 grounded chung phải byte-identical giữa hai nhánh. Block so sánh dùng quỹ đạo main gốc ở control và R3 tương ứng ở treatment; cùng nguồn, input ban đầu, số bước và token học. Không cắt mất bước terminal.

Trước khi mở GPU: render/audit phần dữ liệu chung theo MMR, thêm cùng các quỹ đạo no-call theo tỉ lệ train đã khóa (0,079034), khóa sampler để toàn bộ block R3 được học trước lần đo, kiểm hash/target mask/độ dài/source-family exclusion, rồi CPU2 và preflight4. Bộ 13 nguồn hiện tại chỉ là block action để chứng minh đối chứng khả thi, không phải dataset SFT hoàn chỉnh. Chốt ngân sách pilot ≤2 GPU-giờ và provenance trước launch; không kế thừa loss hay checkpoint của run cũ làm quyết định.

Đo cả hai nhánh và main chưa sửa bằng điểm agent trên cùng train-heldout150. Muốn giao P, treatment phải có cận dưới CI95 của delta >0 so với main và so với nhánh đối chứng, đồng thời không tăng timeout/lỗi/trả rỗng sai. Dùng loss và phân loại lỗi làm chẩn đoán; không chọn theo dev-A, dev-B, validation hay public. Chỉ có số Mac thì chưa đổi BEST.

Đề xuất này **không mở lượt GPU mới và không train full**. Train đầy đủ chỉ khi người dùng nhắn đúng “train full”. R1–R6 hiện đã xong hoặc dừng tại cổng; không có job R đang chạy.

Bằng chứng: `outputs/v11-r5-pilot-agent-decision-01.json`, `outputs/v11-r41-source-match-cpu-01.json`, `outputs/v11-r41-mmr-render-cpu-01.json`, `outputs/v11-r41-structured-action-audit-01.json`; script tái tạo tương ứng trong `outputs/`. Findings R11-0184, R11-0188–0190.
'''
log='''# Research v11 — 05/11/2026

## R

- **R1/R2:** lọc schema không qua cổng (Δ+0,2924; CI[-2,6974;3,3189]); nhóm ID ngoài nguồn bằng 0 nên không thêm retry. Không chạy lại các nhánh này.
- **Dữ liệu:** theo [STaR, Zelikman et al., 2022](https://arxiv.org/abs/2203.14465), R3 pilot có 41/256 quỹ đạo đúng mới; mở rộng giữ 549 quỹ đạo sau review. E5 render còn 427/1.188 cặp, trong đó 116 call không trùng tập trước. R4 grounded bỏ 252 alias thiếu nguồn. Dữ liệu mới chưa được train trong pilot đã khóa.
- **R5 hoàn tất:** main, checkpoint 4 và 8 đều 24,6141/heldout150 gold Mac; Δ0, CI95[0;0], không timeout/lỗi. Hash runtime/model, actual calls và state đã đối soát. Pilot 8 update/32 microbatch không chứa call R3 mới; không đủ để kết luận về SFT/STaR đầy đủ. Không export checkpoint.
- **R6 dừng tại cổng:** [HyPoradise, Chen et al., 2023](https://arxiv.org/abs/2309.15701) gợi ý lợi ích của nhiều bản ASR. Bản sampled cố định cứu được 4 lỗi từ theo oracle TRAIN16, nhưng agent thật giảm 29,1667→27,9167 (Δ−1,25; CI[-3,75;0]); 0 thắng/1 thua/15 hòa, không timeout/lỗi/false-empty. 32 hash và 60 actual calls hợp lệ; 74 đoạn ASR chính giống nhau. Không chạy heldout150 hay sweep.
- **Đo đúng mục tiêu:** [SemDist, Kim et al., 2021](https://www.isca-archive.org/interspeech_2021/kim21e_interspeech.html) là nguồn cho việc tách WER và hiệu quả downstream. [ToolSandbox, Lu et al., 2024/2025](https://machinelearning.apple.com/research/toolsandbox-stateful-conversational-llm-benchmark) nhấn mạnh trạng thái trong quỹ đạo. Các chỉ số phụ ở đây không thay cổng điểm agent.
- **R31/R41 CPU:** đã có block đối chứng 13 nguồn sau render MMR/cap, mỗi nhánh 48 cặp/1.502 token học; 12 chuỗi action khác nhau, 4 chỉ đổi thứ tự. Giúp đo dữ liệu mới mà giảm nhiễu do nguồn/lượng học. Prompt compute vẫn khác nhẹ; chưa có tăng điểm model. [Đề xuất](r11-r31-coverage-proposal.md) ghi rõ phần common/no-call/sampler cần chuẩn bị trước một pilot mới; không tự mở GPU/full train.

Bằng chứng: R-FINDINGS đến R11-0190. R1–R6 terminal; khóa R nhả 20:34:12 VN cho P. Code ASR trước đó qua 797 unittest (7 torch skips) và Ruff; lượt này chỉ CPU audit và tài liệu, không đổi code runtime.
'''
nowtext='''# R-NOW — v11 ACTIVE, model stages terminal
- R/worktree train; user_paused=false; disk429GiB NORMAL; all R model jobs and remote claims terminal.
- Next conditional action: review R31 proposal before a new pilot; no automatic GPU, fulltrain, ASR150, or retry.
- R31 plan research/lifemate/r11-r31-coverage-proposal.md; CPU block ready, full common/no-call dataset and sampler NOT prepared.
- R41 MMR:13/15sourcepairs fit8072;48pairs/1502targettokens eacharm;initialprompt and sources matched;no heldout/selfdemo.
- R41 structured12/13changed sequences,4reorderonly;positionwise17same/9argument/9tool. No measured modelgain.
- R41 report outputs/v11-r41-mmr-render-cpu-01.json;action audit outputs/v11-r41-structured-action-audit-01.json.
- R41 prompttokens319630vs319973 not equalcompute;26historicalE5novelcalls does not prove fullMMR novelty.
- R6 actualTRAIN16 COMPLETE:29.166667 control vs27.916667 sampledASR;delta-1.25 CI[-3.75,0];gateFAIL.
- R6 0timeout/error/falseempty;32validstatehashes/60actualcalls,74primaryASRsegments identical. No heldout150/sweep/candidate.
- R6 report outputs/v11-r6-agent-train16-01/report.json;audit outputs/v11-r6-completion-audit-01.json.
- Rlock released13:34:12UTC;P ownjob nowholdsMac. Do not alterP state/jobs/lock;no R Mac work queued.
- R5 step4/8 COMPLETE150each:24.6141414=control,delta0 CI[0,0],0timeout/error;no selectedcheckpoint/export/candidate.
- R5 decision outputs/v11-r5-pilot-agent-decision-01.json;exactsource/config/model/actualcalls/hash verified.
- R5 8updates/32micro/1148targettokens;7module239616params;frozenhash unchanged;0novelR3calls;no recipe extension.
- R3 expanded909sources3636tasks;549curated,E5render427trajectories1188pairs34empty. Separate expandedpool NOTtrained.
- R33 116nonduplicateE5callpairs/60sources/31tools,0EOSconflicts;novelty is textbased,not learned capability.
- R4grounded03:3092trajectories773sources,replay/hashPASS;252ungroundedaliases removed. No rejected Rmodel in models/.
- R1goldgateFAIL,noaudio/Kaggle;R2unsupportedID0,retrygateFAIL;R8FAIL;R7/16/26/27MLXbackwardFAIL,no repeat.
- R6phase1 oracle4worderrors recovered;phase2 failed agentgate. Prepared150manifest remains unlaunched.
- ASRcode7a88a96:797testsPASS7torchskips,RuffPASS;this checkpoint changes docs/journal only.
- LịchRabsent(local/APIverified),Lpaused;never create replacement. Nohelpers/browser/Pedits;trainfull requires exact train full.
- Findings0190,appendonly;onejournal/run;stateatomic;outputsimmutable;R1–R6 done at gates;no positivecandidate toP.
'''
for filename,value in [('research/lifemate/r11-r31-coverage-proposal.md',proposal),('research/lifemate/research-log-v11.md',log),('research/lifemate/R-NOW.md',nowtext)]:
 p=Path(filename)
 with locked(p):atomic_bytes(p,value.encode())
assert len(nowtext.splitlines())<=30

def state(s):
 s['v11_progress']['R41']={'status':'CPU-MMR-proposal-complete-no-modelrun','report':'outputs/v11-r41-mmr-render-cpu-01.json','audit':'outputs/v11-r41-structured-action-audit-01.json'}
 s['last_cpu_job']={'id':'v11-r41-mmr-render-cpu-01','status':'complete','completed_at':stamp}
 s['next_step']='R1-R6 terminal at gates;R31CPUproposal ready for review. No automatic newGPUrun/fulltraining. Futurepilot needs commonMMR/no-call/sampler prep first.'
 return s
update_state('outputs/train-state.json',state)
def handoff(h):
 h['r_r31_proposal_20261105']={'time':stamp,'status':'CPU-proposal-ready-not-training-candidate','proposal':'.worktrees/train/research/lifemate/r11-r31-coverage-proposal.md','report':'.worktrees/train/outputs/v11-r41-mmr-render-cpu-01.json','source_pairs':13,'pairs_per_arm':48,'target_tokens_per_arm':1502,'quality_gain':False,'candidate_eligible':False,'needs':'No P confirmation job. R1-R6 gates terminal. Futurepilot must prepare identicalMMRcommon/no-call pool andfixedsampler;no automatic training.'}
 return h
update_state('outputs/handoff/candidates.json',handoff)
print('Closed R31 CPU proposal and R1-R6 model stages; findings0190; NOW',len(nowtext.splitlines()),'lines')
