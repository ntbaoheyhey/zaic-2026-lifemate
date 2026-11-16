"""Scoped v28.1 launch: preserve tested B transport and fresh physical admission."""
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
 name=job(key);account='acc19' if key=='s81' else REGISTRY[key]['public_account'];origin=ROOT/'outputs/kaggle'/name/'launch'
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

def physical_reservations(doc, account):
    conservative = copy.deepcopy(doc)
    for row in conservative['claims']:
        if row.get('account') == account and row.get('status') in {'running', 'claimed', 'pushing'}:
            export = HERE / 'exports' / row['job'] / 'preflight.json'
            measurement = HERE / 'measurements-s81-account-r03' / row['job'] / 'preflight.json'
            if export.exists():
                cap = load(export)['physical_gpu_hour_cap']
            elif measurement.exists():
                cap = 2 * load(measurement)['estimate_hours']
            else:
                raise ValueError('Unknown active job physical cap; reconcile before admission')
            row['gpu_hours_estimate'] = max(row['gpu_hours_estimate'], cap)
    return conservative


def share(api, owner, kind, ref, path):
    assert ref.startswith(owner + '/zaic26-v27b-')
    helper = ROOT / '.worktrees/ship/work/v24b/kaggle_common.py'
    node = next(n for n in ast.parse(helper.read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'share')
    namespace = dict(vars(exports))
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(helper), 'exec'), namespace)  # noqa: S102 -- same reviewed share function as B2
    namespace['share'](api, owner, kind, ref, path)


def stage_input(api, owner, plan, files, work):
    launch, stage = work / 'launch', work / 'input'
    stage.mkdir(exist_ok=True)
    for name, source in files.items():
        target = stage / name
        if target.exists():
            assert sha(target) == sha(source)
        else:
            os.link(source, target)
    ref = owner + '/' + input_slug(plan['job'])
    atomic_json(stage / 'dataset-metadata.json', {'id': ref,
        'title': ('ZAIC26 ' + plan['job'] + ' private input')[:50], 'licenses': [{'name': 'other'}]})
    created = launch / 'dataset-create.json'
    if not created.exists():
        assert not (launch / 'dataset-attempt.json').exists(), 'Reconcile earlier create before retry'
        atomic_json(launch / 'dataset-attempt.json', {'time': now().isoformat(), 'ref': ref})
        result = api.dataset_create_new(str(stage), public=False, quiet=True, convert_to_csv=False).to_dict()
        atomic_json(created, result)
        assert not result.get('error')
    observations = wait_for_created_input(api, ref, load(created))
    atomic_json(launch / 'dataset-readiness.json', {'observations': observations})
    share(api, owner, 'datasets', ref, launch / 'sharing-dataset.json')
    for name, source in files.items():
        if name.endswith(('-plan.zlib', '-worker.py')):
            read_dataset_file(api, metadata, ref, name, sha(source), launch / 'input-read')
    return ref


def main(panel, mode):
    assert panel=='s81'
    plan, pre, files, original, local = local_contract(panel)
    job, account = local['job'], local['account']
    work = HERE / 'measurements-s81-account-r03' / job 
    work.mkdir(parents=True, exist_ok=True)
    path = work / 'preflight.json'
    if path.exists():
        assert load(path) == local, 'Preserve changed preparation for diagnosis'
    elif mode == 'plan':
        atomic_json(path, local)
    else:
        raise ValueError('Run local plan and separate check before any network action')
    checked = BUS / 'C' / ('v27C-' + job + '-launch-plan-v281-account-r03.json')
    if mode == 'plan':
        print(json.dumps({'job': job, 'account': account, 'prepared': True, 'GPU_started': False}))
        return
    if mode == 'check':
        assert not checked.exists()
        atomic_json(checked, {'time': now().isoformat(), 'verdict': 'GO', **local,
            'producer_metrics_read': False, 'preparation_sha256': sha(path),
            'scope': 'Recomputed sealed-plan launch contract only; fresh live admission and access still required.'})
        print(json.dumps({'job': job, 'verdict': 'GO', 'scope': 'local launch contract'}))
        return
    check = load(checked)
    assert check['verdict'] == 'GO' and check['preparation_sha256'] == sha(path)
    assert all(check[key] == value for key, value in local.items())
    launch = work / 'launch'
    launch.mkdir(exist_ok=True)
    assert not (launch / 'push-attempt.json').exists(), 'Reconcile earlier push; never repeat'
    assert shutil.disk_usage(ROOT).free >= 95 * 2**30
    api = authenticate(ROOT, account)
    api.upload_complete = runpy.run_path(str(ROOT / 'work/v23a/chunked-upload.py'))['upload_complete']
    api.MAX_UPLOAD_RESUME_ATTEMPTS = 3
    with api.build_kaggle_client() as client:
        request = IntrospectTokenRequest()
        request.token = client.api_token
        identity = client.security.oauth_client.introspect_token(request)
        assert identity.active
        owner = identity.username
    with transport_installed(), soup_installed():
        datasets, kernels = dependencies(VIEW, api, metadata, plan, pre, launch, original)
    assert datasets == local['datasets'] and kernels == local['kernels']
    if mode == 'access':
        print(json.dumps({'job': job, 'account': account, 'pinned_dependencies': 'READABLE', 'GPU_started': False}))
        return
    dataset = stage_input(api, owner, plan, files, work)
    kernel = launch / 'kernel'
    kernel.mkdir(exist_ok=True)
    notebook = VIEW / 'outputs/kaggle' / job / 'launch/kernel/notebook.ipynb'
    shutil.copyfile(notebook, kernel / 'notebook.ipynb')
    assert sha(kernel / 'notebook.ipynb') == pre['notebook_sha256']
    meta = {'id': owner + '/zaic26-' + job, 'title': 'ZAIC26 ' + job,
        'code_file': 'notebook.ipynb', 'language': 'python', 'kernel_type': 'notebook',
        'is_private': True, 'enable_gpu': True, 'enable_internet': True,
        'dataset_sources': [*datasets, dataset], 'kernel_sources': kernels, 'competition_sources': []}
    atomic_json(kernel / 'kernel-metadata.json', meta)
    atomic_json(launch / 'kernel-ready.json', {'account': account, 'plan_sha256': pre['plan_sha256'],
        'private_pinned_reads_verified': True, 'input_sha256': local['input_sha256']})
    if mode == 'prepare':
        print(json.dumps({'job': job, 'account': account, 'private_staged': True, 'GPU_started': False}))
        return
    require_window(account, load(BUS / 'LANES.json'), plan['hard_wall_seconds'], plan['finish_by'], now())
    with transport_installed(), soup_installed():
        current_review(VIEW, plan)
    with edit_claims(ROOT / 'outputs/handoff/kaggle-claims.json', timeout=30, handoff=str(BUS / 'V27-NOW.md')) as doc:
        assert not any(c['job'] == job for c in doc['claims'])
        admission_doc = physical_reservations(doc, account)
        observed = live_admission(api, metadata, admission_doc, 'V27', account, local['physical_gpu_hour_cap'],
            next_deadline=plan['finish_by'], new_kernel=meta['id'],
            concurrency_path=ROOT / 'outputs/handoff/kaggle-concurrency.json')
        stamp = now()
        claim = {'job': job, 'session': 'V27', 'account': account, 'kernel_slug': meta['id'],
            'status': 'claimed', 'claimed_at': stamp.isoformat(),
            'expected_end': (stamp + timedelta(seconds=plan['hard_wall_seconds'])).isoformat(),
            'gpu_hours_estimate': local['physical_gpu_hour_cap'], 'quota_at_claim': observed['gpu_hours_remaining'],
            'quota_shared': bool(observed['inventory_gpu_jobs']), 'concurrent_job_ids': observed['inventory_gpu_jobs'],
            'authorization': AUTH, 'attempt': 1, 'finish_by': plan['finish_by'],
            'evidence_directory': str(work.relative_to(ROOT))}
        doc['claims'].append(claim)
        atomic_json(launch / 'inventory.json', observed)
        atomic_json(launch / 'claim.json', claim)
    atomic_json(launch / 'push-attempt.json', {'time': now().isoformat(), 'notebook_sha256': pre['notebook_sha256']})
    result = api.kernels_push(str(kernel), timeout=str(plan['hard_wall_seconds']), acc='NvidiaTeslaT4').to_dict()
    atomic_json(launch / 'push-result.json', result)
    assert result.get('versionNumber') == 1
    assert not any(result.get(k) for k in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
    assert result['ref'].removeprefix('/code/') == meta['id']
    status = str(api.kernels_status(meta['id']).status).split('.')[-1]
    with edit_claims(ROOT / 'outputs/handoff/kaggle-claims.json', timeout=30, handoff=str(BUS / 'V27-NOW.md')) as doc:
        current = next(c for c in doc['claims'] if c['job'] == job)
        assert current['session'] == 'V27' and current['account'] == account
        current.update(status='running', notebook_version=1, submitted_at=now().isoformat())
        observe_remote_status(current, status, at=now())
    share(api, owner, 'kernels', meta['id'], launch / 'sharing-kernel.json')
    with api.build_kaggle_client() as client:
        detail = metadata(client, {'kind': 'kernels', 'ref': meta['id']})
    assert detail['isPrivate'] and detail['enableGpu']
    assert set(detail['datasetDataSources']) == set(meta['dataset_sources'])
    assert set(detail['kernelDataSources']) == set(meta['kernel_sources'])
    atomic_json(launch / 'privacy.json', {'private': True, 'group_editor_verified': True, 'attachments_verified': True})
    atomic_json(work / 'launched.json', {'time': now().isoformat(), 'job': job, 'account': account,
        'status': status, 'private_group_shared': True, 'weights_downloaded': False})
    print(json.dumps({'job': job, 'account': account, 'submitted': True, 'status': status}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel', choices=list(REGISTRY))
    parser.add_argument('mode', choices=['plan', 'check', 'access', 'prepare', 'push'])
    args = parser.parse_args()
    main(args.panel, args.mode)
