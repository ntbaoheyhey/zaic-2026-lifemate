import pathlib,json,subprocess,hashlib
R=pathlib.Path.cwd();D=R/'outputs/cleanup/2026-11-04-v2'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
checks={};best=json.load(open(D/'best-hashes-before.json'));checks['BEST_hashes']={k:sha(R/k)==v for k,v in best.items()}
a=(D/'active.txt').read_text().splitlines();checks['active_missing']=[p for p in a if not (R/p).exists()]
b=json.load(open(D/'active-files-before.json'));exception='outputs/release/pipeline-01/pipeline-01-chua-qua-cong-timeout.tar';checks['active_file_changes']=[]
for f,s in b.items():
 if f==exception:continue
 p=R/f
 if not p.exists() or [p.stat().st_size,p.stat().st_mtime_ns]!=s:checks['active_file_changes'].append(f)
allowed={'research/lifemate/INBOX-P.md','research/lifemate/P-NOW.md','research/lifemate/HANDOFF.md'};before=json.load(open(D/'tracked-hashes-before.json'));checks['tracked_changes_outside_authorized_notes']=[f for f,h in before.items() if f not in allowed and (not (R/f).exists() or sha(R/f)!=h)]
small=json.load(open(D/'small-output-hashes-before.json'));checks['small_output_changes']=[f for f,h in small.items() if not (R/f).exists() or sha(R/f)!=h]
wt=json.load(open(D/'git-worktrees-before.json'));after={}
for p,old in wt.items():
 status=subprocess.check_output(['git','-C',str(R/p),'status','--porcelain=v1','-uall'],text=True);head=subprocess.check_output(['git','-C',str(R/p),'rev-parse','HEAD'],text=True).strip();after[p]={'status':status,'head':head};print('GIT',p,'status_equal',status==old['status'],'HEAD_equal',head==old['head'])
checks['worktree_heads_unchanged']=all(v['head']==wt[k]['head'] for k,v in after.items());checks['other_worktree_status_unchanged']=all(v['status']==wt[k]['status'] for k,v in after.items() if k!='.')
(D/'git-worktrees-after.json').write_text(json.dumps(after,indent=2))
im=json.load(open(R/'outputs/release/pipeline-01/image.json'));checks['docker_images']={k:subprocess.run(['docker','image','inspect',im[k]],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0 for k in ['image_id','runtime_image_id']}
checks['tests_before_tail']=(D/'tests-before.log').read_text()[-180:];checks['tests_after_tail']=(D/'tests-after.log').read_text()[-180:]
checks['pass']=all(checks['BEST_hashes'].values()) and not checks['active_missing'] and not checks['active_file_changes'] and not checks['tracked_changes_outside_authorized_notes'] and not checks['small_output_changes'] and checks['worktree_heads_unchanged'] and checks['other_worktree_status_unchanged'] and all(checks['docker_images'].values()) and '\nOK\n' in checks['tests_after_tail']
(D/'verification-after.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n');print(json.dumps(checks,ensure_ascii=False,indent=2))
