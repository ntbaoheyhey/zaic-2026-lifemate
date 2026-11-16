import json,os,tempfile,shutil
from pathlib import Path
from autopilot_state import locked,atomic_write,now

def puttext(name,text):
 p=Path(name)
 with locked(p):
  fd,tmp=tempfile.mkstemp(dir=p.parent,prefix='.'+p.name)
  f=os.fdopen(fd,'w');f.write(text);f.flush();os.fsync(f.fileno());f.close();os.replace(tmp,p)

stamp=now();record=json.loads(Path('outputs/v11-p/pipeline03-release-window-02.json').read_text())
assert record['status']=='image-built-structural-smoke-pass'
assert 'Ran 772 tests' in Path('outputs/v11-p/pipeline03-postcleanup-unittest-01.log').read_text()
assert not Path('outputs/handoff/disk-cleanup.lockdir').exists()
events=[('P11-204','Docker03 firstwindow failed beforecleanup becauseDockerdaemon stopped. Restarteddaemon under owncleanup lock; originalfailure kept, no deletion before fallbackverification.','outputs/v11-p/pipeline03-release-window-01.json','confirmed'),('P11-205','Docker03 complete in7minutes:all68measuredpackagefiles SHAexact,tensors5.321691648B;linuxamd64image build andstructuralCPU2 PASS,772postcleanupunittestsPASS. Retiredonly pipeline01exactduplicates/image,freed10.114GiB;ASRhashes/fallbackimage/gitstate unchanged. Builder/imageprune done,Maclock released. NoGPUcontainer/A30test,no tar03yet.','outputs/v11-p/pipeline03-release-window-02.json','confirmed'),('P11-206','Read-only Rstep4 complete150:24.6141414 equalscontrol,delta0 CI[0,0],all150scoresidentical;gateFAIL. Rowns fixedstep8 next; no newFTgain,candidatepromotion or Rstatechanges.','outputs/v11-r5-step4-h150-comparison-01.json','confirmed'),('P11-207','GoogleDrive backupconnector rejects13.732GBtar above512MiBfilelimit. Createdprivate policybackupfolder andpartschild;217byte integrityfile upload+authenticatedstreamreadback byteexact PASS. Metadataaction omitschecksums, so backup requires streamhashverification perpart. No tar uploaded/deleted yet; preparing27x<=500MiB chunks with solelocaltar retained.','outputs/v11-p/drive-readback-probe-01.json','confirmed')]
with locked('research/lifemate/P-FINDINGS.jsonl'):
 f=Path('research/lifemate/P-FINDINGS.jsonl').open('a')
 f.writelines(json.dumps({'id':i,'time':stamp,'claim':claim,'evidence':evidence,'status':status},ensure_ascii=False)+chr(10) for i,claim,evidence,status in events);f.close()
text='''# P-NOW — v11 ACTIVE
- Repo zaic; nhánh codex/lifemate-autopilot; user_paused=false; đĩa449GiB NORMAL.
- User cho tiếp tục18:13 ngày05/11; đúng một lịch P hourlyACTIVE; D/L PAUSED.
## Việc đang chạy
- P5 public634 MMR: part0 acc6 và part1 acc8,317/job,privatev1,4hbudget/job; RUNNING.
- P5monitor PID5435 là chủpoll duy nhất; cách>=10phút,giờkiểm trongrun.json; outputs/v11-p/p5-monitor-01.json.
- Rstep4 COMPLETE150:24,6141414=control,delta0 CI[0,0],gateFAIL; Rđược nhả Mac để chấm fixedstep8.
## Một bước kế tiếp
- Sao lưu tar02 theo27phần<=500MiB vàoDriveprivate,streamSHA từngphần trướcxóa bảnđệm; giữ tar02 tới khi đủbảnbackup kiểmđược. P5terminal ưu tiêncollect634/validate.
- Drivefolder1LoQSmnCsewsHkaCQ1PKIJQ_sOaSbV4Bv;parts1s485zMQ424ybd-H-ZcuSlai2c54AqNZ_;connectorfilelimit512MiB; khôngDriveDesktop.
## Kết quả đã xác nhận
- BEST MMR Kaggle30,557644 vsE527,404971;delta+3,152673;CI[-1,205253;7,747598]cắt0;timeout2/3;emptyđúng8/6;falseempty8/8;chưa publicmới.
- Docker03build/CPU2 PASS;68fileSHA đúngpackageT4,tensor5.321.691.648;772postcleanupunittestPASS;chưaGPUcontainer/A30;final_candidate=false.
- Docker03 receipt outputs/release/pipeline-03/verification.json;supervisor02 COMPLETE19:32:19,khóađãnhả; lần01 lỗiDockerđang tắt,trướcxóa(P11-204/205).
- Dọnpipeline01exactduplicate/image thu10,114GiB;ASR/fallbackimage/gitstategiữ nguyên;chỉcòn2gói/2image và1tar02. Chưa tar03.
- P1mainE5+4,675 vs22,730;publicpipeline02=26,44. MMRMacgold40,717/audio29,723 chỉsànglọc,khôngsuyT4/A30.
- Pipeline03CPU2 từngshard/preflight4/privacy/sourceaccessPASS;772unittest/RuffPASS trướcpush;draftPR7 theoMMR,cònnháp.
## Research/hàng đợi
- Semantic49 giữnguyêncandidate33,đối chứngquota+MMR,phảiqua cảhai;envCPUtorch2.9/BertimportPASS;chưa tải/nạp. SauP5/Docker vàRheldoutstep8,khóa<=15phút.
- R CUDApilot8updates xong;step4khônggain,step8chưa chốt. GiữE5frozenprotocol;khôngtrainfull.
- P2BM25/quota/anchor,P4repair/R1 khôngqua;Set-BM25Research48 loạiCPU;không chạy lại/sweep. ReversekhôngmởvìMMRđãgiữ.
- Research44Kaggle:38wrongtool/36argument. Research45/46:23toolthiếu đãcódemo,28vắng=3bank/7eligibility/18selection;heldoutmất78gold/90audioởselection.
- Research50/52:52rawfield=4fuzzypass/12fuzzyfail/24exactfail/12keypresence;proxycallkhôngphảiofficial/finalstate. Không sửa theodevA(P11-200).
- Research51:23billbindingpairs/5nguồn,pilot32có0;Research53fullnamemaskchưađủ:79/246argthiếumôtả. Khôngđổirecipe(P11-196/203).
- D.5archiveP0 0,294GiB chưa xửlý;khôngxóaoutput/snapshotcũ. Drivebackupủyquyền theo disk-policy,khôngshare/nộp.
## Giới hạn
- Dev-B2/6,validation0/2;P6khoảng13–15/11;trainfull chỉkhilệnhđúng;watchdog30;P<=3account GPU.
- Theo codex-v11-P.md,CHONG-QUEN-CONTEXT.md,disk-policy.md;khôngportal/helper/browser;khôngkếtthúc khi jobchạy.
'''
assert len(text.splitlines())<=30;puttext('research/lifemate/P-NOW.md',text)
puttext('research/lifemate/HANDOFF.md','''# HANDOFF Phiên P — v11 ACTIVE
User resumes18:13VN05/11;user_paused=false;onePautomationACTIVE. Canonical P-NOW and append-only P-FINDINGS.
BEST MMR Kaggle30.557644 vsE527.404971,delta3.152673,CI[-1.205253;7.747598]crosses0;timeouts2/3,falseempty8/8. Both manifests promoted.
P5 private317+317 acc6/8 RUNNING;solemonitor5435 polls>=10min,collects terminal only and validates634. No duplicate pushes/publictuning/portalsubmit.
Docker03 COMPLETE19:32:19:68sourcehashes exact,linuxamd64,CPU2structuralPASS,772testsPASS;noGPUcontainer/A30/finalcandidate.
Oldpipeline01 duplicates/image retired with verifiedrestore+SHA tombstones;ASR/fallbackimage andgitstate preserved;cleanupMaclock released toR.
Rstep4 matchescontrol24.6141414 across150,delta0,gateFAIL. Finish fixedstep8; noFTgain/fulltrain claimed.
Tar02 solelocaltar;Driveconnector512MiBlimit,privatebackupfolder andpartsfolder created;preparing chunkedbackup with streamedSHAreadback before anytar deletion. No publicsharing.
Semantic49 runtime ready,noencoderweightsloaded; afterP5/Docker andRheldout,<=15min Maclock. Bothquota+MMR CPUgates required.
''')
resources='''# LifeMate resources

- Current BEST release: outputs/release/pipeline-03/; exact retained Kaggle MMR package.
- Docker image: lifemate:pipeline-03-main-mmr; linux/amd64.
- Image ID: sha256:ee8f9579f2e2833acc0f3cdc527e6ff5f69903176a081df234630e0f5e630730.
- Package SHA-256: fc8032bb493da4d6537b9360c53db8b82d0a644ed2d18223b5b4b72769bdd85f; all68 measured files verified.
- Build/CPU2 structural smoke and772 postcleanup tests PASS. Verification: outputs/release/pipeline-03/verification.json.
- GPU Docker execution and A30 latency unmeasured; final_candidate=false. Frozen auto dtype only measured FP16 onT4.
- Pipeline03 public634: two private shards running, no validated new submission or public score yet.
- E5 fallback: outputs/release/pipeline-02/, image lifemate:pipeline-02-main-e5; public26.44.
- Single local tar: outputs/release/pipeline-02/pipeline-02-main-e5.tar; 13731727360 bytes.
- Tar SHA-256: 222c1a7808741ee3c8b44aaf3c0293c33e8aa550235c5fef8fd87acfa3088a64.
- Backup in progress: private MyDrive/ZAIC2026-LifeMate-backup; folderID1LoQSmnCsewsHkaCQ1PKIJQ_sOaSbV4Bv; chunkfolderID1s485zMQ424ybd-H-ZcuSlai2c54AqNZ_. Connector512MiBlimit; noDriveDesktop installed. Keep tar02 until allremotechunks streamhashverified.
- Pipeline01 duplicate weights/image retired; metadata and restoration tombstones preserved. Its prior Drive confirmation: outputs/release/pipeline-01/drive.json.
- Notebook provenance: notebooks/pipeline-03/provenance.json. Prior validated public634: outputs/submissions/sub-main-e5-01/submission.jsonl.
- User handles competition submission/sharing; add group Zalo AI Challenge 2026 to private Kaggle notebook/dataset. Backup remains private.
'''
puttext('docs/handover/RESOURCES.md',resources)
p=Path('notebooks/pipeline-03/README.md');s=p.read_text().replace('Docker còn chuẩn bị; packageđãđo dùng auto dtype (FP16 trênT4), chưa đủ bằngchứngA30.', 'Docker03 đã build/CPU2structuralPASS,772postcleanupunittestPASS;gói khớp68file đã đo. Chưa xuất tar03,đang sao lưu tar02 theo giới hạnđĩa. Package dùng auto dtype(FP16 trênT4);chưaGPUcontainer/A30.')
puttext(str(p),s)
print('Saved Docker03 milestone and explicit backup state')
