"""Exact S1 cleanup plan; execution requires new plan-bound user approval."""
import argparse
import json
import os
import shutil
import subprocess
from common import ROOT, HERE, now, load, sha, write

OUT = HERE / 's1-space'
IMAGES = {
    'lifemate:v24-s1-c21-013-f5c1646-wplall-e4-payloadfix': 'sha256:1e27c92631eecb347e286231973064621c15fab9a630959b3516bc541ab2c95e',
    'lifemate:v24-s1-c21-013-f5c1646-wplall-e4': 'sha256:01e1933416b5ee55688c72cb0bf7de186437252054e9cb6c0023770ef43f54cb',
    'lifemate-runtime:v24-s1-c21-013-package-cache': 'sha256:ef1bd80f0ef676ccbaee14b97a975bb7472a002c907f0e71b8484f06ce98a3ee',
}
CONTAINERS = {
    '10646b9670572c1a540c3ddd47ec6803ba23a4297b6af3e934367788eac3d652': IMAGES['lifemate:v24-s1-c21-013-f5c1646-wplall-e4-payloadfix'],
    'ae6946cab0547760039f09cf8add321738305765ca18c02a726eb3d55c754f3f': IMAGES['lifemate:v24-s1-c21-013-f5c1646-wplall-e4'],
}
# Leaf-to-root order; the parent runtime cache is explicitly outside this list.
CACHES = ['2gtuzx43k6ovja559bdxvbhht', 'q6w3rjrms4dibkfafx1nnp11u',
          'wfc9v8ttl6l1a4iwi3s66npeq', 'm5d5c02q1x2ahg0h3kml82lxi',
          'w9gavfz8y4me4hy56htw7ubll', 'x38j3yaqbpzg60476db72z9nk',
          'o7fj4v3jz772evpc1mplxn5gr', 'fyfa2uk1vqoljmnqhgsth4st9']
RECLAIM = ['docker', 'run', '--rm', '--network', 'none', '--privileged', '--pid=host',
           'docker/desktop-reclaim-space@sha256:8b26e45c51632fd78131f3bddca76122bebc1dd8376f16dd26f769c7f33121fd']

def command(*args):
    return subprocess.check_output(['docker', *args], text=True, timeout=60)

def idle():
    assert not command('ps', '-q').strip(), 'A container is running'
    assert not (ROOT/'outputs/handoff/mac-model.lockdir').exists(), 'Mac model/build lock exists'

def snapshot():
    ids = sorted(set(command('image', 'ls', '-q', '--no-trunc').splitlines()))
    images = json.loads(command('image', 'inspect', *ids))
    cids = command('ps', '-aq', '--no-trunc').splitlines()
    containers = json.loads(command('inspect', *cids)) if cids else []
    caches = [json.loads(s) for s in command('buildx', 'du', '--format', 'json').splitlines()]
    archives = {}
    for p in (ROOT/'outputs/release').rglob('*.tar.gz'):
        s = p.stat()
        archives[str(p.relative_to(ROOT))] = [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns]
    return {'time': now().isoformat(), 'free_bytes': shutil.disk_usage(ROOT).free,
            'images': {r['Id']: {k:r[k] for k in ('RepoTags','RootFS','Size')} for r in images},
            'containers': {r['Id']: {k:r[k] for k in ('Name','Image','State','Mounts')} for r in containers},
            'caches': {r['ID']:r for r in caches}, 'archives':archives}

def validate_targets(snap):
    for tag, pin in IMAGES.items():
        assert snap['images'][pin]['RepoTags'] == [tag]
    assert set(snap['containers']) == set(CONTAINERS), 'New or unrelated container; reassess'
    for cid, pin in CONTAINERS.items():
        row = snap['containers'][cid]
        assert row['Image'] == pin and row['State']['Status'] == 'exited'
        assert all(m['Type'] == 'bind' for m in row['Mounts'])
    descendants = {CACHES[-1]}
    while True:
        children = {k for k,r in snap['caches'].items() if descendants.intersection(r.get('Parents') or [])}
        if children <= descendants:
            break
        descendants |= children
    assert descendants == set(CACHES), 'Cache graph changed; reassess'
    assert all(snap['caches'][k]['Reclaimable'] and snap['caches'][k]['Type'] == 'regular' for k in CACHES)
    # The model package layer is shared only by the three explicitly targeted S1 images.
    layer = snap['images'][IMAGES['lifemate-runtime:v24-s1-c21-013-package-cache']]['RootFS']['Layers'][-1]
    assert {k for k,r in snap['images'].items() if layer in r['RootFS'].get('Layers', [])} == set(IMAGES.values())

def verify_preserved(before, after):
    assert after['images'] == {k:v for k,v in before['images'].items() if k not in IMAGES.values()}
    assert after['containers'] == {k:v for k,v in before['containers'].items() if k not in CONTAINERS}
    assert after['archives'] == before['archives']
    assert not set(CACHES).intersection(after['caches'])
    assert set(before['caches']) - set(CACHES) <= set(after['caches']), 'Unrelated cache removed'
    for k in set(before['caches']) - set(CACHES):
        for field in ('Parents', 'Description', 'Type'):
            assert after['caches'][k][field] == before['caches'][k][field]

def main(mode):
    if mode == 'prepare':
        idle()
        snap = snapshot()
        validate_targets(snap)
        commands = [['docker', 'rm', cid] for cid in CONTAINERS]
        commands += [['docker', 'image', 'rm', pin] for pin in IMAGES.values()]
        commands += [['docker', 'buildx', 'prune', '--force', '--filter', 'id='+cid,
                      '--filter', 'type=regular', '--reserved-space', '0'] for cid in CACHES]
        commands += [RECLAIM]
        plan = {'time': now().isoformat(), 'status':'PREPARED_NOT_AUTHORIZED',
                'images':IMAGES,'containers':CONTAINERS,'cache_ids_leaf_first':CACHES,
                'commands':commands,'reclaim_already_free_blocks':True,'snapshot':snap,
                'estimated_reclaimable_bytes':22806000000,'estimate_is_not_free_space':True,
                'protected':'All other images/caches; all host source/weights/results/archives; bind mounts untouched.',
                'required_free_gib_before_s82_transfer':125.73,'script_sha256':sha(__file__)}
        write(OUT/'plan.json',plan)
        (OUT/'PLAN.md').write_text('# Proposed S1 cleanup; not authorized\n\n'
            'Remove exactly three obsolete S1 image objects, their two exited CPU3 containers, and eight listed S1 build-cache records. '
            'Then reclaim already-free Docker VM blocks. Estimated22.806GB (about21.24GiB), not guaranteed. '
            'Keep c720/S2/runtime images, unrelated caches and all host archives, weights, sources, data and results. '
            'No broad prune, force image removal, volume removal or host file deletion.\n\n'
            'Exact plan: `plan.json`; execution requires new user approval bound to its SHA256.\n\n'
            + '\n'.join('- '+tag+' — '+pin for tag,pin in IMAGES.items())+'\n\n'
            + '\n'.join('- Container '+cid for cid in CONTAINERS)+'\n\n'
            + '\n'.join('- Cache '+cid for cid in CACHES)+'\n')
        print(json.dumps({'status':plan['status'],'free_gib':snap['free_bytes']/2**30,
                          'images':3,'exited_containers':2,'exact_cache_records':8,'plan_sha256':sha(OUT/'plan.json')}))
    elif mode == 'execute':
        plan, approval = load(OUT/'plan.json'), load(OUT/'approval.json')
        assert approval['plan_sha256'] == sha(OUT/'plan.json') and approval['explicit_user_answer']
        assert approval['approved_images'] == IMAGES and approval['approved_containers'] == CONTAINERS
        assert approval['approved_cache_ids'] == CACHES and approval['reclaim_already_free_blocks'] is True
        assert plan['script_sha256'] == sha(__file__)
        assert not (OUT/'started.json').exists(), 'Never replay partial or completed cleanup'
        idle()
        before = snapshot()
        validate_targets(before)
        write(OUT/'before.json',before)
        lock = ROOT/'outputs/handoff/disk-cleanup.lockdir'
        lock.mkdir()
        try:
            write(OUT/'started.json',{'time':now().isoformat(),'pid':os.getpid(),'approval_sha256':sha(OUT/'approval.json')})
            with (OUT/'execute.log').open('x') as log:
                for cmd in plan['commands']:
                    log.write(json.dumps(cmd)+'\n');log.flush()
                    subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
            after = snapshot()
            write(OUT/'after.json',after)
            verify_preserved(before,after)
            write(OUT/'result.json',{'time':now().isoformat(),'status':'DONE','free_gib':after['free_bytes']/2**30,
                  'actual_freed_gib':(after['free_bytes']-before['free_bytes'])/2**30,'archives_unchanged':True})
            print(json.dumps(load(OUT/'result.json')))
        finally:
            lock.rmdir()
    elif mode == 'check':
        assert load(OUT/'result.json')['status']=='DONE'
        before, after = load(OUT/'before.json'), snapshot()
        verify_preserved(before,after)
        write(OUT/'check.json',{'time':now().isoformat(),'verdict':'GO','separate_checker':True,
              'free_gib':after['free_bytes']/2**30,'all_other_images_caches_and_archives_preserved':True,
              'plan_sha256':sha(OUT/'plan.json'),'approval_sha256':sha(OUT/'approval.json')})
        print(json.dumps(load(OUT/'check.json')))

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['prepare','execute','check'])
    main(parser.parse_args().mode)
