import json,sys,fcntl,hashlib
from pathlib import Path
from datetime import datetime
sys.path.insert(0,'scripts');sys.path.insert(0,'src')
from diagnose_runs import paired_bootstrap
from lifemate.run_io import atomic_json,atomic_bytes
now=datetime.now().astimezone().isoformat(timespec='seconds')
base=json.loads(Path('outputs/v10-d/main-gold-diagnosis.json').read_text());new=json.loads(Path('outputs/v10-d/main-empty-diagnosis-03.json').read_text());run=json.loads(Path('outputs/v10-d/main-empty-recheck-03.run.json').read_text())
assert run['status']=='complete' and len(run['controls_verified'])==13 and len(run['reused'])==139
pair=paired_bootstrap(base['metrics'],new['metrics'])
old={r['id']:r for r in map(json.loads,Path(base['predictions']).read_text().splitlines())};candidate={r['id']:r for r in map(json.loads,Path(new['predictions']).read_text().splitlines())}
changed=[i for i in old if old[i]!=candidate[i]]
core=json.loads(Path('outputs/v10-d/main-gold152-01.run.json').read_text())['source_sha256'];assert all(hashlib.sha256(Path('src/lifemate',k).read_bytes()).hexdigest()==v for k,v in core.items())
report={'control':base['predictions'],'candidate':new['predictions'],'pair':pair,'changed_output_ids':changed,'controls_verified':len(run['controls_verified']),'reused_unreachable':len(run['reused']),'same19coreSHA':True,'false_empty_control':7,'false_empty_candidate':6,'true_empty_correct_control':6,'true_empty_correct_candidate':6,'decision':'reject this reminder variant; gold delta0 below+1 audio gate','caveat':'No training/EOS/template intervention; failure of this reminder does not establish a training cause.'}
atomic_json('outputs/v10-d/main-empty-paired-03.json',report)
finding={'id':'D-023','time':now,'claim':'H2 initial-empty reminder: maingold31.469298→31.469298,delta0 CI95[0,0],0win0loss152tie. 13controls rerun matched,139unreachable reused;19coreSHAidentical. Falseempty7→6 nhưngtrain1128 chuyển sangwrongargument, trueempty6/11 khôngđổi,0timeout. Loại biếnthể; khôngaudio do goldgain<1.','evidence':{'files':['outputs/v10-d/main-empty-paired-03.json','outputs/v10-d/main-empty-diagnosis-03.json','outputs/v10-d/main-empty-recheck-03.run.json'],'command':'.venv-full/bin/python outputs/v10-d/score_empty_pair.local.py (new output name for recheck)'},'status':'confirmed'}
p=Path('research/lifemate/D-FINDINGS.jsonl');assert not any(json.loads(l)['id']==finding['id'] for l in p.read_text().splitlines());p.open('a').write(json.dumps(finding,ensure_ascii=False)+'\n')
p=Path('research/lifemate/experiments-d.jsonl');p.open('a').write(json.dumps({'id':'d-main-empty-paired-03','time':now,'session':'D','platform':'CPU','result':'outputs/v10-d/main-empty-paired-03.json'},ensure_ascii=False)+'\n')
p=Path('research/lifemate/d5-confirmation.md');s=p.read_text();s+='\n## H2 kết quả hoàn tất — loại biến thể\n\nMain gold31,469298→31,469298, delta0, pairedCI95[0;0],0win/0loss/152tie. 13/13control được rerun và khớp trước can thiệp,139mẫu không đến nhánh tái sử dụng;19coreSHA khớp. Chỉ `train_1128` đổi prediction: từrỗng thành2call nhưng saiargument, điểm vẫn0. False-empty7→6, true-empty đúng6/11 giữ nguyên, không timeout. Nhắc lại có thể thay quyết định dừng ở một mẫu, nhưng không thu được điểm. **Loại** biến thể này; không chạy audio vì goldgain0<1 theo v8.2. Không suy rằng mọi cách sửa prompt vô ích, cũng không coi đây là bằng chứng causal của dữ liệuFT/EOS. D-023, `outputs/v10-d/main-empty-paired-03.json`.\n';atomic_bytes(p,s.encode())
p=Path('research/lifemate/d3-error-taxonomy.md');s=p.read_text();s+='\n**Phản chứng prompt H2 đã xong (D-023):** cùng model/template/EOS và core, thêm reminder ở initial-empty không tăng điểm:31,469298 giữ nguyên,CI95[0;0]. False-empty7→6 nhưng mẫu được gọi tool mới có argument sai. Vì vậy reminder này không giải thích hoặc chữa được phần điểm mất; nguồn training của stopping vẫn chưa được chứng minh nhân quả.\n';atomic_bytes(p,s.encode())
p=Path('research/lifemate/deep-research-v10.md');s=p.read_text().replace('H2 đang đo','Reminder:+0,00').replace('Chờ Mac; control rerun phải khớp output đầu tiên trước can thiệp. Bao gồm cả gold-empty hợp lệ; gold tăng≥1 mới chạy audio.','Delta0,CI95[0;0];13controlkhớp,139mẫu ngoài nhánh giữ nguyên. False-empty7→6 nhưng chuyển sangsaiargument; true-empty6/11khôngđổi. Loại biến thể, không audio (D-023).');atomic_bytes(p,s.encode())
state=json.loads(Path('outputs/v10-d/d10-main-oracle-chunks-03.status.json').read_text())
text=f'''# D-NOW — v10 ACTIVE {now}
- Chỉ thị codex-v10-D.md + CHONG-QUEN-CONTEXT.md; codex/lifemate-autopilot; D6 chưa xong.
- D0/D1/D3/D4 hoàn tất; D2 thiếu names/sequence/mainMacAudio; D5 đã chốt H1/H2 + Lpilots.
- Bước kế tiếp: theo dõi names4chunk38, ghép152 và chấm; supervisor tiếp sequence; mainaudio plan01 sau nhả lock.
- Mac D d10-main-oracle-chunks-03 RUNNING PID6842/session2005, deadline04:28:07; auto nhả≤115min.
- Plan outputs/v10-d/main-oracle-plan-03.json; status d10-main-oracle-chunks-03.status.json; stage {state['stages'][-1]['id']}.
- Mỗi chunk38≤45min; nếu budget_finished, tạo plan mới chỉ những stage chưa chạy; không rerun outputcomplete.
- H2 COMPLETE31.469298 giữnguyên,delta0 CI[0,0];13controlparity/139reuse, falseempty7→6 nhưngargwrong; D-023, loại/khôngaudio.
- H1 L audio25.534670 vs17.881161,+7.653509 CI>0; falseempty32vs17 => chưaquaKagglegate; D-021.
- L_done=true, L khôngmodeljob; phầnL .worktrees/train/research/lifemate/deep-research-v10.md, commit6da25e2.
- MainGold31.469298 vsBEST32.250418,delta-0.781119 CI[-7.52510,5.55246],0timeout; D-017.
- Main wrongtool42/argument32/extra18; oracle nhóm+2.73/+11.16/+5.78; D-018.364labels local d3-labels.jsonl.
- BESTMac audio17.881161→gold32.250418,+14.369256 CI>0; không so chéo T4; D-012.
- Main arguments48.775063/prefix37.603383; BEST54.734469/41.419363; probesđộc lập, khôngcộng.
- Goldreplay train1081+devA152=100%; manual30agreement25/30; noLLM BM25gold23.179825.
- FT falseempty đều decodedrỗng1token; train142step0empty đều goldempty,khôngnhãnfirststop sai; D-013/015/019.
- D-020: BoNfullsuccess5/12khôngtăng; grammar3pairsidentical; khôngscaleRFT/khôngclaimsemanticgain.
- Code8194013 đãpush;687unittest+Ruff PASS; attempt02unpackfailed,giữartifact;03đãfix3giátrị.
- Maintext4.205751296B; totalbound5.138201600B; khôngtảiweights/khôngtrainfull/khôngđổiBEST.
- Đĩa499GiB NORMAL; Kaggle D khôngjobrunning, acc2/5/7/8terminal; V2mainE5audio27.404971.
- D6 draft deep-research-v10.md≤5trang; chờ oracle/mainMacAudio, ghép finalL rồi pause lịchD và chờngườidùng.
- LịchD lifemate-v10-d-ch-n-o-n-m-i-gi ACTIVE; P/R PAUSED; đãviewD, chưapausekhiD6cònviệc.
- Handoff outputs/handoff/research-v10.json; findingsD-000..023; outputv10-d local, khôngcommitaudio/labels/predictions.
'''
atomic_bytes('research/lifemate/D-NOW.md',text.encode())
f=Path('outputs/handoff/research-v10.json.lock').open('a');fcntl.flock(f,fcntl.LOCK_EX);p=Path('outputs/handoff/research-v10.json');d=json.loads(p.read_text());d['D'].update(updated_at=now,step='H2 complete no score gain; main names oracle running',next='Complete names/sequence then main Macaudio',H2_result=report);atomic_json(p,d);f.close();print(json.dumps(report,ensure_ascii=False))
