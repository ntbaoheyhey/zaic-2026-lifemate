import hashlib,json,re,shutil,sys,tomllib
from collections import Counter
from datetime import datetime
from pathlib import Path
sys.path.insert(0,'src')
from lifemate.run_io import atomic_json
base=Path('outputs/v10-d');out=base/'final-completion-audit-01.json'
assert not out.exists()
now=datetime.now().astimezone().isoformat(timespec='seconds')
auto_id='lifemate-v10-d-ch-n-o-n-m-i-gi'
auto=tomllib.loads((Path.home()/'.codex'/'automations'/auto_id/'automation.toml').read_text())
assert auto['status']=='PAUSED'
status=json.loads((base/'d10-final-measurements-04.status.json').read_text())
assert status['status']=='complete' and all(x['status']=='complete' for x in status['stages'])
assert not Path('outputs/handoff/mac-model.lockdir').exists()
pair=json.loads((base/'main-mac-audio-gold-paired-01.json').read_text())
assert pair['pair_audio_to_gold']['samples']==152 and pair['same19coreSHA'] and pair['same_llm_manifest']
reports=['d0-system-walkthrough.md','d1-measurement.md','d2-oracle-ladder.md','d3-error-taxonomy.md','d4-data.md','d5-confirmation.md','deep-research-v10.md']
report_paths=[Path('research/lifemate',x) for x in reports]
assert all(p.exists() for p in report_paths)
report=report_paths[-1].read_text()
assert len(re.findall(r'^## ',report,re.M))==5 and len(report.split())<2100
assert all(s not in report for s in ['Bản chờ','Đang đo','BẢN LÀM VIỆC','D đang hoàn tất'])
audit={'time':now,'status':'complete','D_steps':'D0-D6 complete','L_done':True,'last_supervisor':status['job'],'last_supervisor_status':status['status'],'completed_stages':len(status['stages']),'mac_lock_released':True,'automation_id':auto_id,'automation_status':auto['status'],'main_audio_gold_pair':'outputs/v10-d/main-mac-audio-gold-paired-01.json','report_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in report_paths},'report_sections':5,'report_words':len(report.split()),'free_gib':int(shutil.disk_usage('.').free/2**30),'validation':'152 IDs/hashes/source/model parity passed; documentation references and unique journals checked; source code unchanged in closeout; last full suite687+Ruff in D-022','next':'Wait for user choice; no more experiments, no full train, no BEST change'}
atomic_json(out,audit)
f=Path('research/lifemate/D-FINDINGS.jsonl');ids={json.loads(line)['id'] for line in f.read_text().splitlines()};assert 'D-028' not in ids
record={'id':'D-028','time':now,'claim':'D0–D6 và phầnL hoàn tất; report chung5mục đã ghép đủ oracle/mainaudio và kế hoạch đến16/11. Supervisor cuối9/9stagecomplete, khóaMacnhả; lịchD PAUSED đã kiểm. Không đổiBEST/khôngtrainfull; dừng chờ người dùng chọn hướng. Báo cáo không hứa90 và phân biệt oracle với gain triểnkhai.','evidence':{'report':'research/lifemate/deep-research-v10.md','audit':'outputs/v10-d/final-completion-audit-01.json','L_report':'.worktrees/train/research/lifemate/deep-research-v10.md','L_commit':'6da25e2612f71cfeba9140b50739665231a56c47','automation_id':auto_id,'command':'.venv-full/bin/python outputs/v10-d/finalize_d6.local.py (closeout; read audit for verification, do not rerun state mutation)'},'status':'confirmed'}
with f.open('a') as handle:handle.write(json.dumps(record,ensure_ascii=False)+'\n')
with Path('research/lifemate/experiments-d.jsonl').open('a') as handle:handle.write(json.dumps({'id':'v10-d6-closeout-01','time':now,'session':'D','platform':'CPU/docs','result':str(out)},ensure_ascii=False)+'\n')
h=Path('outputs/handoff/research-v10.json');data=json.loads(h.read_text());assert data['L_done']
data['D'].update(status='complete',updated_at=now,completed_at=now,step='D0-D6 complete; stopped awaiting user choice',next='Wait for user direction; do not resume experiments while D_done=true',awaiting='User choice among the report plan; no automatic full train or BEST change',reports=[str(p) for p in report_paths],D6_draft=None,D6_report_final='research/lifemate/deep-research-v10.md',D6_completion_audit=str(out),automation={'id':auto_id,'status':'PAUSED'},mac_status='All D model stages complete04:50:35+07; shared lock released; no D model job running',mac_request=None,H1_audio_request=None,next_mac_request=None,request_to_L='None; final L contribution integrated, L remains complete',main_mac_audio_gold=pair)
data['D']['preliminary_errors']['caveat']='Heuristic labels; manual BEST review25/30 agreement, not unique causal labels.'
data['D_done']=True
atomic_json(h,data)
now_lines=[
'# D-NOW — v10 COMPLETE '+now,
'- D0–D6 hoàn tất theo codex-v10-D.md + CHONG-QUEN-CONTEXT.md; nhánh codex/lifemate-autopilot.',
'- Bước kế tiếp DUY NHẤT: chờ người dùng chọn hướng trong deep-research-v10.md; không tự chạy thêm thí nghiệm.',
'- Báo cáo chung research/lifemate/deep-research-v10.md; phần L final đã ghép, L_done=true; D_done=true.',
'- LịchD lifemate-v10-d-ch-n-o-n-m-i-gi PAUSED đã kiểm; P/R PAUSED. Không tự bật lại lịch.',
'- Job cuối d10-final-measurements-04 COMPLETE04:50:35+07;9/9stagecomplete; session19486exit0; khóaMacđãnhả.',
'- MainMacAudio23.863304→gold31.469298,+7.605994 CI95[1.469207,13.618421];0timeout; D-027.',
'- Mainaudio152 đủ4chunk38,19coreSHA/LLM khớp;534ASRsegments khớpBEST;state61→71,falseempty8→7.',
'- BESTMacAudio17.881161→gold32.250418,+14.369256 CI95>0; không so chéo T4; D-012.',
'- MainGold31.469298 vsBEST32.250418,delta−0.781119 CI[-7.525102,5.552462]; D-017.',
'- Oracle names50.540414,+19.071115 CI[13.155127,25.172332];thêmargumentgold70.505430; D-024.',
'- Oracle sequence47.872807,+16.403509 CI[9.203125,23.435764];104/152exact,8timeout; khôngtrầnhoànhảo; D-025.',
'- Sequence146/146rejects rawempty trên57mẫu;48chuỗi thiếu là prefix; không146lỗi cúpháp; D-026.',
'- MainGold42wrongtool/32argument/18extra; oracle riêngnhóm+2.73/+11.16/+5.78,khôngcộng; D-018.',
'- H1 BM25Mac:gold+8.503218/audio+7.653509 CI>0 nhưngfalseempty17→32;chưaquaKagglegate; D-021.',
'- H2 reminder delta0 CI[0,0];13controlparity/139reuse;loại/khôngaudio; D-023.',
'- L BoNfullsuccess5/12khôngtăng,grammar3cặpgầnnhauoutputidentical;khôngscaleRFT/modelchưasửa; D-020.',
'- Goldreplay1081train+152devA=100;manual30agreement25/30;noLLM BM25gold23.179825.',
'- FT142step0empty đềugoldempty;template/EOSbyteidentical;chưaquycausal stopping cho training; D-013/015/019.',
'- Lfinal .worktrees/train/research/lifemate/deep-research-v10.md,commit6da25e2;không sửaworktreeL.',
'- Handoff outputs/handoff/research-v10.json;findingsD-000..028;labels/predictionschỉlocal,khôngcommit/upload.',
'- Audit outputs/v10-d/final-completion-audit-01.json;paired main-mac-audio-gold-paired-01.json.',
'- Code8194013 đãpush;687unittest+RuffPASS;closeoutchỉdocs/state,khôngđổiinferencecode.',
'- Đĩa499GiB NORMAL;KaggleD khôngjobrunning,acc2/5/7/8terminal;V2mainE5audio27.404971.',
'- BESTgiữnguyên,khôngtrainfull/khôngnộpportal. Mục tiêu90chưacóbằngchứng;đợi lựa chọn người dùng.'
]
assert len(now_lines)<=30
p=Path('research/lifemate/D-NOW.md');temp=p.with_suffix('.md.tmp');temp.write_text('\n'.join(now_lines)+'\n');temp.replace(p)
for file in ['D-FINDINGS.jsonl','experiments-d.jsonl']:
 rows=[json.loads(line) for line in Path('research/lifemate',file).read_text().splitlines()]
 assert all(n==1 for n in Counter(x['id'] for x in rows).values())
print(json.dumps({'status':'complete','D_NOW_lines':len(now_lines),'report_words':len(report.split()),'automation':'PAUSED','audit':str(out)},ensure_ascii=False))
