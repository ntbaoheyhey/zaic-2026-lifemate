import hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
sys.path[:0]=['src','scripts']
from autopilot_state import atomic_write,update_state,append_experiment,now,locked
job='v11-p-main-bm25-audio152-01';prefix=Path('outputs/v11-p')/job
stamp=now();report_path=Path('outputs/v11-p/pause-20261105-0834.json')
assert not report_path.exists()
supervisor=json.loads(Path(str(prefix)+'-supervisor/run.json').read_text())
assert supervisor['status']=='failed' and supervisor['error_type']=='KeyboardInterrupt'
for pid in [39883,43159,43160]:
 try:os.kill(pid,0)
 except ProcessLookupError:pass
 else:raise RuntimeError(f'P process still exists: {pid}')
assert not Path('outputs/handoff/mac-model.lockdir').exists()
preds=[json.loads(s) for s in prefix.with_suffix('.jsonl').read_text().splitlines()]
traces=[json.loads(s) for s in prefix.with_suffix('.traces.jsonl').read_text().splitlines()]
assert len(preds)==len(traces)==118 and [r['id'] for r in preds]==[r['id'] for r in traces]
files=[prefix.with_suffix(ext) for ext in ['.jsonl','.traces.jsonl','.asr.json','.run.json']]
report={'id':'v11-p-pause-20261105-0834','time':stamp,'user_paused':True,'reason':'User needs to take Mac outside; pause task and save handoff','job':job,'status':'interrupted-by-user','completed_predictions':118,'expected_predictions':152,'remaining':34,'P_processes_stopped':[39883,43159,43160],'shared_mac_lock_released':True,'automation_A':'not-present-update-returned-does-not-exist; no replacement created','automation_local_inventory':'all existing LifeMate schedules PAUSED','kaggle_open_claims':[],'kaggle_cancelled':False,'preserved_files_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},'original_run_metadata':'Still says running because SIGTERM interrupted worker; treat this stop sidecar and supervisor as authoritative. Do not rewrite immutable old output.','quality_gate':'NOT_EVALUATED incomplete118/152; BEST unchanged','resume':'Wait explicit user resume. If same day, verify hashes/source/model/control before new output segment for34remaining and fresh aggregate. If different day, renew same-day paired control/screen; do not qualify mixed-day partial.'}
atomic_write(report_path,report)
def pause(state):
 state.update(user_paused=True,status='paused',paused_at=stamp,pause_reason=report['reason'],next_step=report['resume'],running_jobs=[],cpu_jobs=[])
 state['pause_automation']={'id':'lifemate-v6-ki-m-tra-v-ti-p-t-c-m-i-gi','status':'not-present','verified_at':stamp,'no_replacement_created':True}
 state['v11'].update(user_paused=True,paused_at=stamp,automation_A='not-present',current_step='P2 BM25 audio interrupted by user after118/152',mac_job=None,pause_report=str(report_path),next_step=report['resume'])
 return state
update_state('outputs/autopilot-state.json',pause)
with locked('outputs/handoff/candidates.json'):
 path=Path('outputs/handoff/candidates.json');data=json.loads(path.read_text())
 data['P_v11'].update(updated_at=stamp,user_paused=True,mac_job=None,status='paused-by-user',note='User taking Mac outside. P supervisor and worker stopped;118/152 outputs preserved. No new P job until explicit resume; no BM25 gate/BEST change.',pause_report=str(report_path))
 atomic_write(path,data)
run=json.loads(prefix.with_suffix('.run.json').read_text())
append_experiment('research/lifemate/experiments.jsonl',{'id':job,'session':'P','at':stamp,'partition':'dev-A','platform':'mac-mlx','input_mode':'audio','commit':run['commit'],'decision':'interrupted-by-user','reason':report['reason'],'completed_predictions':118,'planned_samples':152,'quality_evaluated':False,'pause_report':str(report_path),'note':'No gate decision from partial data; one journal for interrupted run.'})
entry={'id':'P11-043','time':stamp,'claim':'User requested pause to take Mac outside. P supervisor/worker/queue stopped;118predictions/traces preserved withSHA,34remaining,sharedlock released. No quality gate or BEST change,no Kaggle cancellation/openclaims. Existing A id missing in app; all local LifeMate schedules alreadyPAUSED,no replacement created. P state and sharedhandoff user_paused=true.','evidence':str(report_path),'status':'confirmed'}
p=Path('research/lifemate/P-FINDINGS.jsonl');assert entry['id'] not in p.read_text();f=p.open('a');f.write(json.dumps(entry,ensure_ascii=False)+'\n');f.close()
nowtext='''# P-NOW — v11 PAUSED by user
## Trạng thái
user_paused=true; người dùng mang Mac ra ngoài; không tự tiếp tục đến khi có lệnh.
P supervisor43159/worker43160/queue39883 đã dừng08:34:24VN; khóa Mac đã nhả.
Lịch A id cũ không còn tồn tại; mọi lịch LifeMate local đang PAUSED; không tạo lịch mới.
Không có claim Kaggle mở; không huỷ Kaggle; không sửa worktree/state/job R.
Đĩa456GiB NORMAL; nhánh codex/lifemate-autopilot.
## Điểm dừng
P2 BM25audio152-01 dừng118/152; prediction và trace118 khớp; còn34; CHƯA chấm/cổng.
Stop/hash authority: outputs/v11-p/pause-20261105-0834.json; worker.run.json cũ còn running,không sửa snapshot.
GoldBM25+5,980576,CI[0,054785;11,987821],falseempty10vs7→đủ thử audio.
## Bước kế tiếp
Chờ người dùng resume. Cùng ngày:kiểm hash/control rồi chạy34còn lại ở output mới,aggregate mới;không ghiđè.
Khác ngày:renew control/screen cùng ngày;không qualify mixed-day partial. Trả lượt Mac choR theo handoff khiresume.
## Việc đã xong
P1 BEST mainE5 Kaggle27,404971 vs22,730263;Δ4,674708;CI[-0,274671;10,176261];timeout10→3;empty3→6/11.
P5 pipeline02/634 từS kiểmSHA PASS;DockerCPU/build/tar PASS; chưaA30/GPUcontainer; docs/handover/RESOURCES.md.
Tar duy nhất outputs/release/pipeline-02/pipeline-02-main-e5.tar; chưaDriveDesktop nên giữlocal.
## Hàng đợi đã khóa
P2 quota/anchor gold plans sẵn;goldΔ≥1 mới audio;audioΔ>0/CIlo>−0,5/falseempty≤+2 mớiKaggle.
P3 FP16snapshot,runner/scorer,724tests/Ruff,CPU2PASS;finalpreflight4/quota/sourceaccess/claim phải kiểm lại.
P4 R1gold+0,292<1→dừng audio;repair gold plan/CLIpreflightPASS,chờsauP2/P3.
Research9 request-only và11 MMR CPUREJECT vìempty tăng;10coverageceiling lưu;không đổiP2.
Commit research gần nhất ddd39b0; P-FINDINGS append-only; HANDOFF.md cập nhật điểm dừng.
## Giới hạn
Dev-B2/6;validation0/2;P6 khoảng13–15/11;khôngtrainfull;watchdog30;tensor5.321.691.648PASS.
'''
assert len(nowtext.splitlines())<=30
p=Path('research/lifemate/P-NOW.md');temp=p.with_suffix('.tmp');temp.write_text(nowtext);os.replace(temp,p)
handoff='''# HANDOFF Phiên P — v11 PAUSED, 05/11/2026 08:34 VN
Người dùng: “tạm dừng tác vụ. lưu handoff, mình cần đem máy ra ngoài”. Không tự resume.
Trạng thái chính: research/lifemate/P-NOW.md; bằng chứng append-only: P-FINDINGS.jsonl.
P Mac supervisor43159,worker43160,queue39883 đã dừng; khóa shared đã nhả; không còn job P chạy.
BM25 audio có118/152 prediction và118trace, còn34; chưa chấm hoặc quyết định cổng.
Bản dở giữ nguyên outputs/v11-p/v11-p-main-bm25-audio152-01.*.
Stop report/hash: outputs/v11-p/pause-20261105-0834.json; metadata run cũ ghi running vì bị dừng, không sửa snapshot.
Autopilot state và P_v11 shared handoff đã user_paused=true; một journal cho run bị ngắt.
Lịch A id cũ không tồn tại theo app; mọi lịch LifeMate local đều PAUSED; không tạo lịch thay thế.
Không có claim Kaggle mở và không huỷ Kaggle. Không can thiệp worktree/state/job R.
BEST vẫn mainE5 checkpoint200: Kaggle27,404971; pipeline02 và634 kiểmSHA PASS; Docker tar giữlocal vì chưaDriveDesktop.
P2 goldBM25+5,980576; quota/anchor tiếp theo sau audio hoàn chỉnh và lượt Mac củaR.
Research CPU request-only và MMR bị loại theo cổng empty; không đổi ngưỡng; kết quả/nguồn đã push ddd39b0.
Repair P4 plan và CLIpreflight sẵn; sauP2/P3. P3 cần đủ cổng,source/quota thật,CPU2/finalpreflight4 và claim.
Khi user resume:cùng ngày kiểm toàn bộhash/provenance rồi chạy34 mẫu còn lại với output mới và aggregate mới.
Nếu khác ngày,renew control/screen cùng ngày; không dùng partial mixed-day cho cổng. Không overwrite outputs cũ.
Không trainfull, không public tuning; dev-B2/6,validation0/2; P6 khoảng13–15/11.
'''
p=Path('research/lifemate/HANDOFF.md');temp=p.with_suffix('.tmp');temp.write_text(handoff);os.replace(temp,p)
backup=Path('outputs/handoff-backups/v11-p-pause-20261105-0834');backup.mkdir(parents=True,exist_ok=False)
for path in ['research/lifemate/P-NOW.md','research/lifemate/HANDOFF.md','research/lifemate/P-FINDINGS.jsonl','outputs/autopilot-state.json','research/lifemate/experiments.jsonl']:
 shutil.copy2(path,backup/Path(path).name)
(backup/'git-head.txt').write_text(subprocess.check_output(['git','rev-parse','HEAD'],text=True))
print(json.dumps({k:report[k] for k in ['status','completed_predictions','remaining','shared_mac_lock_released','automation_A','kaggle_cancelled']}))
