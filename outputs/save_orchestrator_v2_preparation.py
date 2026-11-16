import ast
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path('scripts').resolve()))
from autopilot_state import append_experiment, atomic_write, now, update_state


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(Path(p).read_text())


stamp = now()
head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
logdir = Path(Path('outputs/orchestrator-v2-preparation-logdir.txt').read_text())
inventory = read(logdir / 'v1-inventory.json')
assert all(Path(p).is_file() and digest(p) == h for p, h in inventory.items())
assert set(inventory) == {str(p) for p in Path('.codex-orchestrator').rglob('*') if p.is_file() and not p.is_symlink()}
assert digest('outputs/splits.json') == '5ebddbe4a99ba835766e06f1e033cc9df36d14ed19624f409bd2d8af9b96cfa4'
for f in ['orch-lifemate.py', 'test/run-tests.sh', 'test/codex']:
    assert digest(Path('tools/codex-orchestrator')/f) == digest(Path('.codex-orchestrator-v2/src')/f)
assert Path('.codex-orchestrator-v2/GOAL.md').read_bytes() == Path('.codex-orchestrator-v2/src/GOAL.md').read_bytes()
fake = Path('outputs/logs/orchestrator-v2-fake-tests-01.log').read_text()
unit = Path('outputs/logs/orchestrator-v2-unittest-final-01.log').read_text()
assert '32 passed, 0 failed' in fake and 'Ran 235 tests' in unit and unit.rstrip().endswith('OK')
assert 'All checks passed!' in Path('outputs/logs/orchestrator-v2-ruff-final-01.log').read_text()
assert '112 files already formatted' in Path('outputs/logs/orchestrator-v2-format-final-01.log').read_text()
queue = read('.codex-orchestrator-v2/queue.json')
runtime = read('.codex-orchestrator-v2/state.json')
assert len(queue['tasks']) == 14 and all(t['status'] == 'pending' for t in queue['tasks'])
assert runtime['runs'] == 0 and not Path('.codex-orchestrator-v2/lock.pid').exists()
preflight = read('research/lifemate/orchestrator-v2-preflight.json')
preparation = {
    'at': stamp, 'status': 'ready-for-user-start', 'source_head_before_commit': head,
    'branch': 'codex/lifemate-autopilot', 'pr_base': 'main', 'pr': 'create one draft after preparation commit; see state.pr/HANDOFF for receipt',
    'tasks': 14, 'initialized': True, 'real_orchestrator_started': False,
    'runtime_runs': 0, 'model_jobs_started': 0, 'v1_preserved_files': len(inventory),
    'g1': {'report': 'research/lifemate/g1-recheck.json', 'passed': False, 'reason': 'dev-B relative timeout and P95 guards fail'},
    'g2': {'status': 'control-complete-unscored', 'samples': 152, 'audio': 534, 'candidate': 'pending'},
    'g3': {'status': 'T017 artifacts verified; final gate/report/journal unfinished', 'passed': False},
    'budgets': preflight['budgets'],
    'verification': {'unittest': 235, 'skipped': 0, 'ruff_check': 'PASS', 'ruff_format': 'PASS', 'formatted_files': 112, 'fake_codex_passed': 32, 'fake_codex_failed': 0, 'initial_ruff_failures': '11 lint errors and formatting in newly merged orchestrator; corrected without inference source changes'},
    'logs': ['outputs/logs/orchestrator-v2-unittest-final-01.log', 'outputs/logs/orchestrator-v2-ruff-final-01.log', 'outputs/logs/orchestrator-v2-format-final-01.log', 'outputs/logs/orchestrator-v2-fake-tests-01.log'],
    'prepared_files_sha256': {str(p): digest(p) for p in [Path('.codex-orchestrator-v2/src')/x for x in ['GOAL.md', 'seed.json', 'RUN.txt', 'orch-lifemate.py', 'test/run-tests.sh', 'test/codex']]},
    'source_fixes': ['Remove obsolete baseline/PR routing from role safety prompt', 'Verifier distinguishes scientific gate failure/discard from completed experiment task', 'Preserve accepted T009 ASR reuse decision', 'Bound diagnostic log reads', 'Lint/format and executable mode', 'Pin fake CODEX_BIN regardless of inherited environment; test not_before and STOP_AT'],
    'launch_command_file': '.codex-orchestrator-v2/src/RUN.txt',
}
assert not Path('research/lifemate/orchestrator-v2-preparation.json').exists()
atomic_write('research/lifemate/orchestrator-v2-preparation.json', preparation)

for event in [
    {'id': 'G1-recheck-v2-01', 'decision': 'G1-fail-relative-latency-reconfirmed', 'reason': 'CPU-only scripts/check_gates v3 recheck from hash-verified existing aggregates; task completion PASS is not scientific G1 PASS. No inference/replay or held-out charge.', 'report': 'research/lifemate/g1-recheck.json', 'score': {'dev_b_control': 24.51893939393939, 'dev_b_candidate': 31.500000000000007, 'delta': 6.9810606060606055}, 'timing': {'control_timeouts': 2, 'candidate_timeouts': 4, 'control_p95': 27.8943, 'candidate_p95': 29.397, 'allowed_p95': 28.8943}},
    {'id': 'ORCH-v2-preparation-01', 'decision': 'ready-for-manual-start-not-launched', 'reason': '14-task GOAL/seed initialized locally; fake32/32, unittest235 and Ruff green; old orchestrator preserved; T009 accepted, G2 completed control verified and G3 unfinished scope reconciled. No model jobs.', 'report': 'research/lifemate/orchestrator-v2-preparation.json'},
]:
    append_experiment('research/lifemate/experiments.jsonl', {**event, 'at': stamp, 'partition': 'none-existing-artifacts-only', 'commit': head, 'dev_b_uses': 2, 'validation_uses': 0, 'new_model_runs': 0, 'additional_heldout_uses': 0})


def transform(state):
    state.setdefault('orchestrator_v2_preparation_history', []).append(state['orchestrator_v2_preparation'])
    state['orchestrator_v2_preparation'] = {**preparation, 'report': 'research/lifemate/orchestrator-v2-preparation.json'}
    state['instruction_source'] = 'research/lifemate/codex-orchestrator-v2-prompt.md'
    state['session_scope'] = 'Preparation only: v2 init and fake tests complete; human must start real orchestrator. No model job or real codex exec started by this chat.'
    state['pr_target'] = 'main'
    state['previous_pr'] = {'number': 6, 'state': 'MERGED', 'base': 'main', 'merged_at': '2026-11-02T23:54:07+07:00'}
    state['g1_recheck'] = {'report': 'research/lifemate/g1-recheck.json', 'passed': False, 'at': stamp}
    state['t009_acceptance_override'] = {'at': stamp, 'accepted_by_user': True, 'reason': 'Historical transcript printing is a log hygiene error, not contest violation; artifacts accepted; no rerun or downstream blocker.', 'historical_verdicts_preserved': True}
    if isinstance(state.get('t009_safety_blocker'), dict):
        state.setdefault('t009_safety_blocker_history', []).append(state['t009_safety_blocker'])
    state['t009_safety_blocker'] = {'active': False, 'status': 'resolved-by-user-v2', 'override': 't009_acceptance_override'}
    state['p3_audio']['status'] = 'control-complete-unscored-candidate-pending'
    state['p3_audio']['source_lock'] = 'Control complete; preserve outputs/g2-source-01 immutable through candidate and analysis. Candidate must use pinned plan/source hashes.'
    for member in state['p3_audio']['members']:
        if member['id'] == 'G2-control-dev-A-audio-01':
            member.update(status='complete-unscored', completed_at='2026-11-02T23:05:46+07:00', samples=152, resume_needed=False)
    state['p3_audio']['preparation_audit'] = 'research/lifemate/orchestrator-v2-preflight.json'
    state['t017_verification'].update(status='artifacts-verified-final-gate-pending', v2_preflight='research/lifemate/orchestrator-v2-preflight.json')
    state['p4_preparation'].update(status='g3-artifacts-present-final-gate-pending', slot_audit_status='complete T017', asr_augmentation_status='complete197+5 examples', asr_export_audit_status='passed T017', next='Finalize p4-g3.json, journal, provenance reconciliation and commit; do not rerun completed T009/T017 artifacts.')
    state['p2_v3']['v2_exception'] = {'authorized': ['L3', 'L4'], 'baseline': 'C1 flags OFF', 'historical_plateau_preserved': True, 'reset_counters': False, 'limits_unchanged': '10 total new P2 iterations,4 total latency runs', 'no_other_p2_reopen': True}
    state['native_latency_followup']['status'] = 'v2 authorizes only L3/L4 separately versus C1; not launched/reserved yet; historical1/4 unchanged'
    state['next_step'] = 'User starts .codex-orchestrator-v2/src/RUN.txt line2 in Terminal; no automatic launch by preparing chat.'
    for item in state['queue']:
        if item.get('id') == 'P4-train-ASR-01':
            item.update(task_status='accepted-by-user-v2', safety_acceptance='accepted-log-hygiene-decision', note='Reuse completed artifacts; historical v1 task verdict preserved outside this operational queue.')
        if item.get('id') == 'G2-control-dev-A-audio-01':
            item.update(status='complete-unscored', completed_at='2026-11-02T23:05:46+07:00', resume_needed=False)
    state['orchestrator_v2_queue'] = [{'id':t['id'], 'title':t['title'], 'depends_on':t['depends_on'], 'goal_link':t['goal_link'], 'not_before':t.get('not_before')} for t in queue['tasks']]
    assert state['dev_b_uses']==2 and state['validation_uses']==0
    assert state['p2_v3']['new_iterations']==3 and state['p2_v3']['consecutive_discards']==3
    return state


update_state('outputs/autopilot-state.json', transform)
handoff = f'''# HANDOFF — {stamp}; orchestrator v2 READY, chưa khởi chạy
## Chỉ thị hiện hành và Git
Nguồn mới: research/lifemate/codex-orchestrator-v2-prompt.md (bản user03/11),GOAL .codex-orchestrator-v2/GOAL.md.
GOALv2 > codex-cli-resume-prompt.md > mega-prompt-v3.md > v2.1;luật thi/held-out giữ nguyên.
Nhánh codex/lifemate-autopilot; một draft PR mới vào main,số/URL cập nhật sau commit/push đầu tiên.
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
Evidence research/lifemate/orchestrator-v2-preparation.json và orchestrator-v2-preflight.json.
Logs outputs/logs/orchestrator-v2-{{fake-tests-01,unittest-final-01,ruff-final-01,format-final-01}}.log.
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
Artifacts outputs/g2-control-dev-a-audio-01.{{jsonl,traces.jsonl,run.json,asr.json}} giữ nguyên.
Worker/supervisor logs outputs/logs/g2-control-dev-a-audio-01-{{worker,supervisor}}.log;chỉtail5.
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
Loss exclusive-end/padding0;checkpoint/trainloader cótest. Reports outputs/p4-g3-{{gold-audit,asr-audit,metadata-parity}}-01.json.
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
'''
assert len(handoff.splitlines()) <= 150
p=Path('research/lifemate/HANDOFF.md')
fd,tmp=tempfile.mkstemp(prefix='.HANDOFF-',dir=p.parent);os.close(fd)
Path(tmp).write_text(handoff);os.replace(tmp,p)
print('Preparation report, two aggregate journal records, atomic state and HANDOFF saved.')
print('HANDOFF lines:',len(handoff.splitlines()),'; v1 preserved files:',len(inventory),'; budgets unchanged.')
