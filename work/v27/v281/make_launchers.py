from common import HERE,B
s=(B/'launch_pilot_pair_r02.py').read_text()
prefix='''"""Scoped v28.1 launch: preserve tested B transport and fresh physical admission."""
import argparse,ast,copy,json,os,runpy,shutil,sys,re
from datetime import timedelta,datetime
from pathlib import Path
from contextlib import nullcontext
from common import ROOT,HERE,B,REGISTRY,AUTH,FINISH,job,load,sha,now,check_public,base_inputs
import launch_export as exports
sys.path[:0]=[str(ROOT/p) for p in ('scripts','src','outputs/handoff/v22/A/g1/operations-source-v1','outputs/kaggle/group-sharing-20261105-01')]
from kaggle_claims import edit_claims,live_admission,observe_remote_status
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from share_records import metadata
from v25_collect import authenticate
from v25_launch import read_dataset_file,wait_for_created_input
from v26a_kaggle import checkpoint_reads
from lifemate.run_io import atomic_json
BUS=ROOT/'outputs/handoff/v22'
VIEW=ROOT
transport_installed=nullcontext
soup_installed=nullcontext

def input_slug(name):
 assert name in [job(k) for k in REGISTRY]
 return 'zaic26-'+name+'-input'

def require_window(account,lanes,seconds,finish_by,stamp):
 assert account in lanes['lanes']['M']['accounts'] and account!='acc13'
 assert not lanes['transfers']
 assert stamp<=datetime.fromisoformat('2026-11-16T15:00:00+07:00'),'W4b launch cutoff passed'
 assert finish_by==FINISH and stamp+timedelta(seconds=seconds)<=datetime.fromisoformat(finish_by)

def current_review(repo,plan):
 key=plan['v281_candidate'];actual,_,_,_,_=check_public(key,raw=False)
 assert actual==plan

def local_contract(key):
 plan,pre,files,parents,kernels=check_public(key,raw=False)
 name=job(key);account=REGISTRY[key]['public_account'];origin=ROOT/'outputs/kaggle'/name/'launch'
 cpath=BUS/'C'/('v27C-'+name+'-plan.json');review=load(cpath)
 assert review['verdict']=='GO' and review['plan_sha256']==sha(origin/'plan.local.json') and review['preflight_sha256']==sha(origin/'cpu-preflight.json')
 assert review['common_sha256']==sha(HERE/'common.py') and review['tests_result_sha256']==sha(HERE/'tests-result.json')
 require_window(account,load(BUS/'LANES.json'),plan['hard_wall_seconds'],plan['finish_by'],now())
 original,datasets=base_inputs()
 result={'job':name,'account':account,'session':'V27','panel':'public','plan_sha256':pre['plan_sha256'],'notebook_sha256':pre['notebook_sha256'],'preflight_sha256':sha(origin/'cpu-preflight.json'),'datasets':datasets,'kernels':kernels,'input_sha256':{n:sha(p) for n,p in files.items()},'plan_checker':str(cpath.relative_to(ROOT)),'plan_checker_sha256':sha(cpath),'launcher_sha256':sha(Path(__file__)),'finish_by':plan['finish_by'],'estimate_hours':pre['estimate_hours'],'physical_gpu_hour_cap':5.0,'training':False,'inherited_launcher_sha256':sha(B/'launch_pilot_pair_r02.py')}
 return plan,pre,files,original,result

def dependencies(repo,api,metadata,plan,pre,launch,original):
 _,_,_,parents,kernels=check_public(plan['v281_candidate'],raw=False)
 claims=load(ROOT/'outputs/handoff/kaggle-claims.json')['claims']
 for i,(pp,ppre,spec,record,init) in enumerate(parents):
  claim=next(c for c in claims if c['job']==spec['job']);assert claim['status']=='done' and claim['last_remote_status']=='COMPLETE' and claim['notebook_version']==1
  with api.build_kaggle_client() as client:
   detail=metadata(client,{'kind':'kernels','ref':claim['kernel_slug']})
  assert detail['isPrivate'] and detail['currentVersionNumber']==1
  destination=launch/'source-read'/('parent-'+str(i));destination.mkdir(parents=True,exist_ok=True)
  for name,pin in checkpoint_reads(pp,spec).items():
   paths,cursor=api.kernels_output(claim['kernel_slug']+'/1',str(destination),file_pattern='^'+re.escape(name)+'$',quiet=True,force=False,page_size=100)
   assert not cursor and any(sha(p)==pin for p in paths),'Pinned parent read failed'
 datasets=load(original/'kernel-metadata.json')['dataset_sources']
 for i,ref in enumerate(datasets):
  if ref.endswith('-input'):filename='public-input/manifest.json';pin=plan['input_manifest_sha256']
  else:filename='config.json';pin=pre['checkpoint_spec']['asr_sha256']['config.json']
  read_dataset_file(api,metadata,ref,filename,pin,launch/'source-read'/('dataset-'+str(i)))
 return datasets,kernels

'''
body=s[s.index('def physical_reservations'):]
body=body.replace("/ 'attempt02'",'').replace('V27LB','V27').replace('V27B-NOW.md','V27-NOW.md').replace('v27C-' + "' + job + '-launch-plan-r02.json'", 'v27C-' + "' + job + '-launch-plan-v281.json'")
body=body.replace("owner + '/zaic26-v27lb-'", "owner + '/zaic26-v27b-'")
body=body.replace("'USER-APPROVED v27.9-B4'",'AUTH')
body=body.replace("choices=['public', 'a152']","choices=list(REGISTRY)")
(HERE/'launch_public.py').write_text(prefix+body)
e=(B/'launch_export.py').read_text()
e=e.replace("ROOT = Path(__file__).resolve().parents[4]\nHERE = Path(__file__).parent", "from common import ROOT,HERE,REGISTRY,AUTH,job")
e=e.replace("startswith('v27lb-')", "startswith('v27b-')").replace("['lanes']['B']","['lanes']['M']").replace("== 'B'", "== 'M'").replace('V27LB','V27').replace('V27B-NOW.md','V27-NOW.md').replace('research/lifemate/v27-LEARN-B.md','research/lifemate/v27-LEARN.md')
e=e.replace("'codex-v27-B.md B2'",'AUTH').replace("'USER-APPROVED v27.9 lane B B2'",'AUTH')
e=e.replace("job = args.job", "job = args.job\n    assert job in [jobname(k,'merge') for k in REGISTRY]")
e=e.replace('from common import ROOT,HERE,REGISTRY,AUTH,job','from common import ROOT,HERE,REGISTRY,AUTH,job as jobname')
e=e.replace("if (pre.get('wall_cap_hours')", "if (stamp > datetime(2026,11,16,15,tzinfo=ZoneInfo('Asia/Ho_Chi_Minh')) or pre.get('wall_cap_hours')")
(HERE/'launch_merge.py').write_text(e)
