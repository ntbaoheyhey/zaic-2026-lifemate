import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path('scripts').resolve()))
from autopilot_state import append_experiment, atomic_write, now, update_state
from lifemate.run_io import atomic_bytes

base = Path('.codex-orchestrator/verification/T003-final-01')
read = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
state = read('outputs/autopilot-state.json')
plan = read('research/lifemate/e3n-experiment-plan.json')
verified = read(base / 'completion-verification.json')
meta = read('outputs/e3n-dev-a-gold-01.run.json')
diagnosis = read('outputs/e3n-vs-c1-dev-a-diagnosis-01.json')
metrics = read('outputs/e3n-dev-a-gold-01.metrics.json')
gate = read('research/lifemate/e3n-dev-a-gate-01.json')
legacy = read('research/lifemate/e3n-dev-a-legacy-gate-01.json')
control, candidate = diagnosis['runs']
pair = diagnosis['paired']
commit = subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip()
at = now()
summary_path = 'research/lifemate/e3n-recheck-empty-done-dev-a-summary.json'
assert not Path(summary_path).exists()
assert verified['passed'] and metrics['missing_predictions'] == 0
assert pair['bootstrap_repeats'] == 1000 and pair['seed'] == 2026
assert not gate['passed'] and not gate['checks']['gain']
assert all(v for k,v in gate['checks'].items() if k != 'gain')
assert state['p2_v3']['consecutive_discards'] == 2 and state['p2_v3']['new_iterations'] == 3
assert state['best']['id'] == 'C1' and state['best']['flags'] == []
assert 'Ran 225 tests' in (base/'unittest.log').read_text() and (base/'unittest.log').read_text().rstrip().endswith('OK')
assert (base/'ruff-check.log').read_text().strip() == 'All checks passed!'
assert '106 files already formatted' in (base/'ruff-format.log').read_text()
reason = 'Discard under v3 section3.2 step6: delta +0.8223684211 with CI95 [0,1.8421052632] fails the strict positive lower bound and is below +2 points. Empty and relative latency guards pass. This is the third consecutive discard (L1, E2n, E3n): freeze P2 on C1 under section7.2, keep recheck_empty_done OFF, and advance existing G1/P3/P4 work.'
artifacts = dict(verified['artifacts'])
for p in ['outputs/e3n-dev-a-gold-01.run.json','outputs/e3n-dev-a-gold-01.metrics.json','outputs/e3n-vs-c1-dev-a-diagnosis-01.json','research/lifemate/e3n-dev-a-gate-01.json','research/lifemate/e3n-dev-a-legacy-gate-01.json']:
    artifacts[p] = {'sha256':sha(p)}
provenance = {
    'inference_commit':meta['commit'],'analysis_commit':commit,'source_sha256':meta['source_sha256'],
    'source_note':verified['source_note'],'source_snapshot':plan['source_snapshot'],
    'dataset_sha256':meta['dataset_sha256'],'manifest_sha256':meta['manifest_sha256'],
    'selection_sha256':meta['selection_sha256'],'splits_sha256':plan['data_sha256']['outputs/splits.json'],
    'models':meta['models'],'model_sha256':plan['model_sha256'],'tensor_audit':plan['tensor_audit'],
    'reservation_fingerprint':verified['reservation_fingerprint'],
    'analysis_source_sha256':{p:sha(p) for p in ['scripts/diagnose_runs.py','scripts/check_gates.py','src/lifemate/evaluate.py']},
}
p2_after = {'new_iterations':3,'max_iterations':10,'consecutive_discards':3,'plateau_threshold':3,'plateau_reached':True,'frozen':True,'best':'C1','latency_runs':1,'max_latency_runs':4}
summary = {
    'kind':'Full dev-A gold TRAIN PROXY comparison; not official scorer or competition score',
    'run_id':'E3n-dev-A-gold-01','at':at,'partition':'dev-A','factor':'recheck_empty_done only on native C1',
    'control':control,'candidate':candidate,'paired':pair,
    'scoring_convention':{'gate_metric':'score_with_recorded_timeouts','candidate_unadjusted_proxy_score':metrics['score'],'candidate_timeout_adjusted_proxy_score':metrics['score_with_recorded_timeouts'],'note':'Both paired bootstrap and gates use the same timeout-adjusted metric as previous P2 decisions.'},
    'activation':verified['activation'],'activation_definition':'Trace events with empty_done_rechecked == true; actual executed calls match every prediction in both runs.',
    'gate':gate,'legacy_gate':legacy,'decision':'discard','reason':reason,'kept':False,'best_after':'C1','flag_default_after':False,
    'p2_v3_after':p2_after,'heldout':{'dev_b_uses':1,'validation_uses':0,'new_uses':0},
    'completion':{'samples':152,'paired_traces':152,'provenance_fields_identical':True,'integrity_checks_passed':len(verified['checks']),'supervisor_pid':29817,'worker_pid':29818,'started':verified['prior_job']['started'],'ended':verified['last_job']['ended'],'returncode':0,'actual_calls_preserved':True},
    'config':meta['config'],'provenance':provenance,'artifacts':artifacts,'evidence_directory':str(base),'commands':str(base/'commands.txt'),
    'tests':{'unittest':225,'skips':0,'ruff_lint':'PASS','ruff_format':'PASS','formatted_files':106,'source_changed_for_this_task':False},
    'measured':['152/152 paired dev-A predictions and traces; 31 provenance/integrity checks pass.','16 recheck events in 16 samples; 3 paired scores improved, 0 declined, 149 equal.','Timeouts 9 to 5; P95 30.0214 to 28.0837 seconds.','Empty full-score cases 7/11 unchanged; rare score 22.8 unchanged.'],
    'interpretation':'Observed gains do not meet the predeclared controller iteration gate. Faster M3 timing does not change the experiment into a latency run after observing results.',
    'limitations':['Gold transcript train-proxy scoring, not audio or official competition quality.','M3 cooperative deadlines, not measured CUDA or a verified hard watchdog.','Tests and crash smoke are correctness evidence only.','No dev-B, validation, new inference, replay or external API call in this completion step.'],
    'next_task':'Existing T008 owns G1 confirmation; T006 CPU fix and T009 ASR are no longer blocked by E3n. Skip T005/T007 P2 inference because plateau is reached. No new followup task.',
}
atomic_write(summary_path, summary)
append_experiment('research/lifemate/experiments.jsonl', {
    'id':'E3n-dev-A-gold-01','at':at,'partition':'dev-A','commit':commit,'decision':'discard','reason':reason,
    'config':meta['config'],'control':'C1','candidate_score':candidate['score'],'control_score':control['score'],
    'paired':pair,'timing':{'control_timeouts':control['timeouts'],'candidate_timeouts':candidate['timeouts'],'control_p95_seconds':control['p95_seconds'],'candidate_p95_seconds':candidate['p95_seconds']},
    'activation':verified['activation'],'summary':summary_path,'gate':'research/lifemate/e3n-dev-a-gate-01.json',
    'legacy_gate':'research/lifemate/e3n-dev-a-legacy-gate-01.json','provenance':provenance,'artifacts':artifacts,
    'p2_v3_after':p2_after,'best_after':'C1','dev_b_uses':1,'validation_uses':0,'new_heldout_uses':0,
})

def update(old):
    assert old['p2_v3']['consecutive_discards'] == 2 and not old['running_jobs']
    old['p2_v3'].update(consecutive_discards=3,plateau_reached=True,frozen=True,frozen_at=at,frozen_best='C1',status='frozen-after-three-consecutive-discards',last_decision='E3n discarded; P2 frozen on C1',last_decision_at=at)
    old.setdefault('p2_stop_history',[]).append(old['p2_stop'])
    old['p2_stop']={'rule':'v3 sections1.3 and7.2: three consecutive discards freeze P2 and advance','three_consecutive_discarded':True,'discarded_runs':['L1','E2n','E3n'],'active':True,'scope':'P2 controller/latency iterations only; G1/P3/P4/P5 remain authorized','best':'C1','g1_passed':False,'at':at}
    result={'score':candidate['score'],'delta_points':pair['delta_points'],'ci95':pair['ci95'],'timeouts':candidate['timeouts'],'p95_seconds':candidate['p95_seconds'],'activation_samples':16,'activation_events':16,'kept':False,'decision':'discard','reason':reason,'summary':summary_path,'gate':'research/lifemate/e3n-dev-a-gate-01.json'}
    old['p2_results']['E3n']=result
    old['pending_experiment'].update(status='complete',decision='discard',completed_at=verified['last_job']['ended'],scored_at=at,summary=summary_path,gate=result['gate'])
    old['last_experiment']={**old['pending_experiment'],'partition':'dev-A','mode':meta['mode']}
    old['last_completed_experiment']={'id':'E3n-dev-A-gold-01','summary':summary_path,'decision':'discard'}
    old['progress_snapshot']={'at':at,'jobs':[],'last_completed':{'id':'E3n-dev-A-gold-01','completed':152,'total':152,'status':'complete-discarded'}}
    old['next_step']='P2 frozen on C1 after L1/E2n/E3n consecutive discards. Existing T008 G1 confirmation next; no T005/E9 or T007/E10 P2 inference. T006 CPU fix and T009 train ASR may proceed now the slot is free; recheck PID/provenance before any launch. No new held-out use here; baseline CLI until G1.'
    old['native_latency_followup'].update(status='P2 frozen after third consecutive discard; no further P2 latency runs',freeze_reason='v3 section7.2 plateau',frozen_at=at)
    for q in old['queue']:
        if q['id']=='E3n-dev-A-gold-01':
            q.update(status='complete',decision='discard',completed_at=verified['last_job']['ended'],scored_at=at,summary=summary_path,gate=result['gate'])
        elif q['id']=='P4-train-ASR-01':
            q.pop('waiting_for',None)
            q['slot_release_note']='E3n complete at19:02:33 VN; T009 must recheck slot and current script/model/data provenance before launching.'
    old['tests_passed']=225
    old['completed_steps'].append('T003-E3n-final-score-discard-P2-freeze')
    old['t003_verification'].update(status='COMPLETED_PENDING_COMMIT',at=at,evidence=str(base),acceptance=str(base/'acceptance.json'),summary=summary_path,gate=result['gate'],tests=225,ruff='PASS',completed_at_check=152,remaining='Commit/push and final acceptance receipt',integrity_checks=31,recheck_after_s=1800)
    return old

update_state('outputs/autopilot-state.json', update)
handoff = f'''# HANDOFF — cập nhật {at}, RUNNING
## Giai đoạn và cổng hiện tại
P2 controller đã FROZEN vì3 discard liên tiếp; best C1; G1 chưa qua, T008 sở hữu xác nhận tiếp theo.
RESUME qua orchestrator được user duyệt theo GOAL§0; pause15:03:42 VN đã kết thúc.
Nguồn research/lifemate/codex-mega-prompt-v3.md thay v2.1 khi khác nhau; không điểm dừng hỏi người.
Orchestrator gọi tuần tự codex exec hợp lệ; worker không tự gọi Codex/subagent/helper/AI khác.
Branch codex/lifemate-autopilot; draft PR#6 vào codex/lifemate-baseline, không merge/force-push.
Workspace /Users/bao/Documents/ChatGPT/zaic; dataset /Users/bao/Downloads/train+public_test.
## Cấu hình tốt nhất hiện tại
C1=native E1,Qwen3.5-4B MLX4bit; ASR Qwen3-ASR-0.6B8bit; chưa adapter; flags OFF.
Dev-A gold29.0883458647/100;9 timeout;P95=30.0214s; audio/CUDA chưa đo.
So G0 baseline16.2171052632:delta+12.8712406015,CI[7.1925516917,18.8347431078].
G0 timeout12,P9530.0255;v3 relative guard qua;CLI baseline giữ đến G1.
Native rare22.8 so27.0 trên25 mẫu; G1 chưa chạy dev-B; không gọi eligibility là G1 pass.
## Job đang chạy
Không có model job trong state; E3n supervisor29817/worker29818 đều absent,đã kiểm PID+command+start.
E3n start2026-11-02T18:25:39+07:00,end19:02:33 VN,returncode0;152/152 predictions+traces.
Command/provenance:research/lifemate/e3n-launch-01.json và e3n-experiment-plan.json; --resume được dùng.
Worker outputs/logs/e3n-dev-a-gold-01-worker.log;supervisor outputs/logs/e3n-dev-a-gold-01-supervisor.log;tail -n5 only.
Outputs e3n-dev-a-gold-01.jsonl/.traces.jsonl/.run.json;source snapshot outputs/e3n-source-01/lifemate giữ nguyên.
Source13 files khớp plan/snapshot/inference commit3082316;source đã hết khóa nhưng không sửa trong T003.
Trước job kế tiếp luôn kiểm lại slot+PID identity/start;không relaunch E3n/E2n.
## Bước vừa xong
T003 E3n complete/discard:timeout-adjusted score29.9107142857,delta+0.8223684211,CI95[0,1.8421052632].
Bootstrap1000 seed2026;3 higher,0 lower,149 equal;recheck16 events/16 samples;actual calls preserved152/152.
Timeout5 soC1=9;P9528.0837 so30.0214;empty7/11,rare22.8 unchanged;v3 gain FAIL,empty/latency PASS.
Unadjusted proxy30.1738721805 ghi riêng;gate luôn dùng score_with_recorded_timeouts như các vòng trước.
Discard theo v3§3.2.6;CI lower=0 vàdelta<2;không đổi hậu nghiệm sang latency run để giữ.
L1/E2n/E3n=3 discard liên tiếp:freeze P2/C1 theo§7.2;flags OFF;skip T005/E9 và T007/E10 inference.
Summary e3n-recheck-empty-done-dev-a-summary.json;gate e3n-dev-a-gate-01.json;legacy gate giữ riêng.
Journal E3n-dev-A-gold-01 appended once;31 integrity checks PASS;225 unittest/no skips,Ruff lint+format PASS106 files.
Evidence .codex-orchestrator/verification/T003-final-01/;commit/push receipt ở state.t003_verification và T003 handoff.
Smoke10 crash-only trước full:0 timeout/errors,không claim quality;launch commitc0d2ed6 giữ lịch sử.
T002 E2n discard:score29.0883458647,delta0,CI[0,0],equal152;ask_continued0 events;timeout8,P9530.0123.
Summary e2n-ask-continues-dev-a-summary.json;gate e2n-dev-a-gate-01.json;commit124485c pushed.
L1 discard:score26.29699,delta-2.79135,CI[-7.47097,1.89463],timeout6,P9529.7091;noninferiority fail.
Summary l1-compact-spec-dev-a-summary.json;không chạy lại L1/E2n/E3n.
## Việc CPU đã chuẩn bị
T004 E9 default-OFF --ask-policy-fix native-only đã tích hợp CLI→pipeline→native;commit3082316 pushed.
Train audit151/151 ask cuối,91/151 params required;SYSTEM chỉ required chưa suy ra,input/history/read;không bịa giá trị.
Report e9-ask-policy-integration-01.json;8 E9 tests;không model/held-out use;không chạy T005 sau plateau.
T006 E10 default-OFF implementation49a6e38;parent allOf/patternProperties bug fix còn staged,không áp dụng trong T003.
Patch .codex-orchestrator/verification/T006-e10-parent-schema-02/parent-schema-fix.patch;manifest ở cùng thư mục.
3 regression tests/8 parent keywords;old32 failed subtests;staged222/no skips,Ruff/no-dev-leak2 PASS.
T006 tiếp theo:kiểm manifest/apply sau khi xác nhận E3n exit,full suite+Ruff+leak,commit/push;không chạy T007 vì plateau.
Report e10-parent-schema-fix-preparation-02.json;giữ patch/output cũ,E9 và default OFF.
T001 RESUME/trainer library9 CPU tests committed ca78707;WIP backup giữ nguyên.
T012 trainer CPU complete225 tests/no skips,25 completion tests incl15 trainer;Ruff PASS;commit979d2d7 pushed.
Report p5-completion-trainer-02.json;journal T012-P5-trainer-CPU-01;state.t012_verification giữ receipt.
Reject train/train-heldout source/example overlap;pin ordered source IDs;synthetic MLX LoRALinear resume bit-identical.
Adapters/Adam/RNG/cursor/BF16,early-stop patience/ties/best checkpoint giữ;frozen base excluded/unchanged.
Older checkpoints reject changed provenance;chưa real training;không bypass resume check.
T013 còn runner/provenance,train loader,BF16/memory,smoke50,LoRA/G4;đòi G1 đã chốt+G3 qua.
## P4/G3 và ASR
Original1081 train bỏ1 near-duplicate bằng metadata:1026 train+54 train-heldout;không tuning held-out labels/results.
P4 replay1080 samples/2472 calls,77 empty,108 ask-plus-action;one ToolEnv/source;roundtrip7104/7104 examples.
Outputs/p4-gold-trajectories-01;partition outputs/p4-training-partition-01/manifest.json.
Mỗi renderer3370 train+182 loss-heldout;gold export audit1080 sources PASS,exact/Jaccard>0.8 leakage absent.
Loader completion-only;loss exclusive-end,token-weighted eval,không padding;MLX default_loss cũ sai padding.
Native token audit3391 kept/drop161>8192;8192 cap audit chưa phải final training config.
Reports p4-gold-export-audit-01.json,p4-exclusive-end-loss-01.json,p4-loss-mask-audit.json.
ASR preflight1080 nguồn/3516 audio;P4-train-ASR-01 planned,chưa launch,chưa checkpoint/transcripts/report run.
Command trong state.queue:transcribe_training.py --root dataset --manifest outputs/p4-training-partition-01/manifest.json --asr-model models/qwen3-asr-0.6b-8bit --output-dir outputs/p4-train-asr-01 --resume.
T009 slot đã được giải phóng;phải kiểm script/model/data provenance hiện tại,không dùng preflight13:40 mù.
T009 wait evidence .codex-orchestrator/verification/T009-wait-01/acceptance.json là lịch sử;không relaunch T003.
ASR slot audit/augmentation/export audit code+tests xong;chưa audit thực vì chưa ASR;lọc non-fuzzy gold-present scalars.
Reports p4-asr-augmentation-implementation-01.json,p4-asr-export-audit-implementation-01.json.
G3 chưa qua:thiếu train ASR,slot audit thật,final export/leakage/token audit và render theo best sau G1.
Static LoRA p5-lora-static-plan-01.json:124 modules/16 layers,16,232,448 params;rank16/alpha32/scale2;ASR c799e83.
## CUDA và giới hạn bằng chứng
CUDA prep outputs/cuda-latency-c1-02:224 files/152 dev-A,no labels/final_state;report cuda-latency-preparation-01.json.
Docs/kaggle-latency.md;HF revisions/license/date đã kiểm;chưa model remote/CUDA/audio/watchdog measurement.
Native prefill65.706%,length4/466=0.858%:E4n ineligible<=3%;SYSTEM376<512 aligned cache chunk:L2 chưa đủ điều kiện.
Không suy CUDA/A30 từM3;unit tests/replay/parity/smoke không phải model quality.
G5 cần CUDA P95<=25s,timeouts<=2%,hard watchdog30s;legacy functions/results giữ nguyên.
## Hàng đợi và lịch
P2 freeze xong sớm;existing T008 G1 baseline+best80 dev-B pair;reserve/journal trước chạy,không dùng ở T003.
T006 CPU fix,T009/010 ASR/G3,T011 audio,T013 LoRA/G4,T014 CUDA,T015 G5,T016 bundle;không tạo duplicate tasks.
T005/T007 P2 inference skip vì plateau;E6 chỉ xét đường được phép sauG1 trước08/11,không tự mở lại P2.
03/11 latency;05/11 G1;04/11 đêm train ASR;06/11 audioG2/G3;06–09/11 LoRA;10/11 G4.
11–12/11 CUDA;13/11 validation;14–15/11 bundle;freeze16/11;hết hạn freeze best,chuyển tiếp,không claim unmet gate.
Queue.json orchestrator READ-ONLY;không job mới trong T003 completion;chỉ làm đúng một task rồi exit.
## Kỷ luật và kiểm tra
Test:LIFEMATE_DATA_ROOT='/Users/bao/Downloads/train+public_test' .venv-full/bin/python -m unittest discover -s tests.
Ruff:.venv/bin/ruff check . và .venv/bin/ruff format --check .;225 tests PASS,no skips.
Bare nohup từng mất worker;dùng detach_job/launch_job với --resume,log+PID/identity/start trong state.
Automation30phút PAUSED;không timer/heartbeat/backup schedule mới,bỏ stale deliveries;save sau mỗi bước.
User-edited codex-cli-resume-prompt.md unchanged SHA256 a274f8524abfd708ec360846f0f58db909e75855e52084baeb7acbd403e3d77f.
## Compaction
CLI0.166.0;observed context258400;setting180880 scope total;runtime chưa xác minh.
Receipt ~/.codex/handoffs/context-compact/config-20261101T170809-4f639e30.json.
Lưu handoff trước native compaction;save file không phải compaction;không app-server mới/sửa history.
## Việc người dùng làm sau
Người dùng chạy notebookGPU bằng tài khoản Kaggle khi sẵn sàng;chỉ chuẩn bị bundle/docs,không cloud run trong scope này.
Rebuild CUDA bundle theo best cuối;không dừng việc Mac và không gọi prep là đo CUDA.
## Đã bỏ qua vì vượt giới hạn
Da bo qua vi vuot gioi han: thêm P2 E9/E10 inference sau3 discard liên tiếp;freeze C1 và chuyển existing G1/P3/P4.
Không chi tiền/thêm model-data/merge/force-push;không submit contest portal.
## Ngân sách held-out
Dev-B1/6,validation0/2 không đổi;P2 cũ3,v3 mới3/10;latency1/4;consecutive discards3,plateau reached.
G1 baseline+candidate pair=1 use theo v3§7.3;pair khác tính từng run,journal đủ từng member.
Training/few-shot/trajectories chỉ original train;agent input không label/final_state/hidden env;one ToolEnv/sample.
splits SHA2565ebddbe4a99ba835766e06f1e033cc9df36d14ed19624f409bd2d8af9b96cfa4 bất biến.
'''
assert len(handoff.splitlines()) <= 150
atomic_bytes('research/lifemate/HANDOFF.md', handoff.encode())
print(json.dumps({'decision':'discard','score':candidate['score'],'delta_points':pair['delta_points'],'ci95':pair['ci95'],'p2_frozen':True,'best':'C1','journal_appended':True,'handoff_lines':len(handoff.splitlines()),'summary':summary_path,'tests':225}))
