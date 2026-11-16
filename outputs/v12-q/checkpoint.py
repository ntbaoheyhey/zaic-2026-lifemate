from pathlib import Path
import json,os,hashlib
from datetime import datetime,timezone,timedelta
now=datetime.now(timezone(timedelta(hours=7))).isoformat()
d=json.loads(Path('outputs/v12-q/analysis.json').read_text())
entries=[
('Q12-002','Updated D3 taxonomy: current MMR gold40.7174, old base gold32.2504; gold31-32 is not current ceiling.',{'taxonomy':d['taxonomy'],'analysis':'outputs/v12-q/analysis.json'}),
('Q12-003','R1 high recall does not isolate mechanism:39/41 oracle-rescued cases retain all gold tools,0 exact predicted sets. Conclusion(c), insufficient controlled evidence to distinguish distractors from positive hint/guard/empty oracle.',{'r1':d['r1'],'code':['scripts/diagnostic_oracles_v10.py:43','scripts/diagnostic_oracles_v10.py:55','.worktrees/train/src/lifemate/native_agent.py:408']}),
('Q12-004','Small-n uncertainty is principally unquantified between-run variation plus measurable paired sampling uncertainty; paired normal planning needs1552 cases for+2points/80%power/two-sidedalpha.05.',{'noise':d['noise'],'repeat_evidence':['outputs/v11-p/research18-selection-isolation-01.json','outputs/v11-p/research21-selection-isolation-01.json','outputs/v11-p/research34-mmr-selection-isolation-01.json'],'repeat_observation':'133gold/131audio/83gold identical-prompt subsets have identical outputs; not independent full152 repeats'}),
('Q12-005','Main/fast use completion-only loss, not observations; main307updates selects200 by loss; fast131updates drops1406/2450 rows. No first-turn E5 template mismatch found in existing audit.',{'training':d['training'],'sources':['outputs/kaggle/v7-b-main-resume-01/results/lora-epoch/summary.json','outputs/kaggle/v7-b-main-resume-01/results/lora-epoch/run.json','outputs/kaggle/v6-ft-fast-epoch-01/results/lora-epoch/summary.json','outputs/v11-p/research16-template-audit-01.json','scripts/train_lora_cuda.py:137','scripts/completion_dataset.py:31'],'main_best_loss':.06768958084064758,'fast_loss':.0884407937422741,'common48_main_loss':.0697934,'main_lr':.0001,'fast_lr':.0001}),
('Q12-006','R5 fixed pilot changed small adapter but no measurable score;8updates32microbatches1148targettokens, no novelR3calls; both steps4/8 score24.6141414 on150. Does not test expandedR3 or matched MMR training.',{'sources':['outputs/kaggle/v11-r5-cuda-pilot-01/results/pilot/run.json','outputs/v11-r5-pilot-agent-decision-01.json','outputs/v11-r5-cuda-pilot-protocol-01.json','outputs/v11-r5-mixed-e5-cpu-01/report.json'],'lr':1e-5,'adapter_parameters':239616,'modules':7,'mixed_pairs':5935,'expanded_r3_not_in_pilot':True}),
('Q12-007','R3/R4 valid source isolation but raw volume overstates independent coverage; R31 novelty mainly text/reorder, full MMR common data and sampler absent.',{'r3r4':d['r3r4'],'sources':['outputs/v11-r3-expanded-curated-01/report.json','outputs/v11-r4-entities-grounded-cpu911-03/report.json','outputs/v11-r3-expanded-render-e5-02/report.json','outputs/v11-p/research57-r31-review-01.json','outputs/v11-p/research59-multicall-supplement-01.json','.worktrees/train/research/lifemate/r11-r31-coverage-proposal.md'],'r31_90':{'same_tool_multiset':90,'text_changed':83,'reorder_only':6,'identical':1,'changed_numeric_id_date':0},'r3_render':{'trajectories':427,'pairs':1188,'empty':34}}),
('Q12-008','302-case development panel is partition-valid if source-family isolation remains frozen, but not a fresh unbiased test after repeated adaptive use; keep separate strata.',{'partition':d['partition'],'bank':'outputs/e5-fewshot-bank-v4-02/examples.jsonl','bank_rows':530,'bank_heldout150_overlap':0,'sources':['outputs/splits.json','outputs/dev-ab.json','outputs/v8-r-agent-heldout-150-01/manifest.json']}),
('Q12-009','Auxiliary ASR16 shows-1.25points from one worse/15equal cases; cannot establish universal ASR failure or project a score ceiling.',{'source':'outputs/v11-r6-agent-train16-01/report.json','scores':[29.1666666667,27.9166666667],'delta':-1.25,'ci95':[-3.75,0]})
]
p=Path('research/lifemate/Q-FINDINGS.jsonl');old=p.read_text() if p.exists() else ''
with p.open('a') as f:
 for eid,claim,evidence in entries:
  if '"'+eid+'"' in old:continue
  evidence['reproduce']='PYTHONPATH=src:scripts .venv-full/bin/python outputs/v12-q/analyze.py; read cited JSON/code only'
  f.write(json.dumps({'id':eid,'time':now,'claim':claim,'evidence':evidence,'status':'confirmed'},ensure_ascii=False)+'\n')
Path('research/lifemate/q-internal-metrics-v12.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
with Path('research/lifemate/q-sources.jsonl').open('a') as f:
 for query,files in [
 ('Q1 D3 taxonomy on unchanged predictions; Q2 predicted-set overlap with oracle rescued cases',list(d['input_sha256'])),
 ('Q3 completion masking/template/LR/update/cap and heldout loss',entries[3][2]['sources']),
 ('Q4 paired sample variance and same-prompt repeat evidence',entries[2][2]['repeat_evidence']),
 ('Q5 R3/R4 coverage and independent source novelty',entries[5][2]['sources'])]:
  f.write(json.dumps({'time':now,'query':query,'sources':files,'method':'read/count/statistics only; no model','command':'PYTHONPATH=src:scripts .venv-full/bin/python outputs/v12-q/analyze.py'},ensure_ascii=False)+'\n')
Path('research/lifemate/Q-NOW.md').write_text(f'''# Q-NOW — v12 RESEARCH ONLY
- Cập nhật {now}; repo zaic; đĩa428GiB NORMAL.
- Đã đọc codex-v12.md, CHONG-QUEN-CONTEXT.md; chỉ nghiên cứu, không model.
- P hourly PAUSED; R absent; Q hourly ACTIVE (lifemate-v12-q-nghi-n-c-u-m-i-gi).
- Đã ghi v12 research tiếp quản vào INBOX-P/R cả repo chính và train.
- P/R ghi model jobs terminal; không poll/sửa/hủy job. Backup tar02 để P hoàn tất, không khởi động thêm.
- Q1 xong: D3 BEST MMR Kaggle30.5576, goldMac40.7174; không dùng32.25 như trần hiện tại.
- Q2 xong: recall309/318,39/41oracle-rescued đủtool,0exactsets; kết luận(c).
- Q3 xong: main307/select200,fast131,R5step8; completion-only; cap fast bỏ57.4%; pilot không novelR3calls.
- Q4 xong: pairedSD0.28117,ướcN1552 cho+2/80%;302mẫu hợp lệ nhưng adaptive,không đủpower.
- Q5 xong: R3 549/501nguồn/130tools;R4 3092/773/145;R31text/order,fullMMRchưa sẵn.
- Kết quả: outputs/v12-q/analysis.json; research/lifemate/q-internal-metrics-v12.json; Q-FINDINGS Q12-001..009.
- Script phân tích local: outputs/v12-q/analyze.py; không commit code/model/data/prediction.
- Bước kế tiếp: viết q-internal-v12.md ≤4trang và phần nội bộ của pipeline-v12-design.md; cập nhật handoff.
- Chờ W: Q-W1..4 trong outputs/handoff/research-v12.json; chưa có W report ở train.
''')
print('checkpoint',now,len(entries))
