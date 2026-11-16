"""Retire only the superseded c1178/ASR2 image, preserving current releases."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('action', choices=['prepare', 'check', 'execute', 'postcheck'])
args = parser.parse_args()
out = repo / 'work/v27/retire-v22-image-v279'
old = repo / 'outputs/release/v22-solution1'
image_id = 'sha256:ca40d2d9f190cf983ad9e6a30744d8d99a2d0c3065df07876cfca16999edee88'
tag = 'lifemate:v22-solution1-c1178-asr2'
load = lambda path: json.loads(path.read_text())
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
now = lambda: datetime.now().astimezone().isoformat()
def run(*args):
    return subprocess.check_output(['docker', *args], text=True, timeout=120)
def save(path, data):
    with path.open('x') as stream:
        json.dump(data, stream, indent=2); stream.write('\n')
def inventory():
    images = [json.loads(line) for line in run('image', 'ls', '--no-trunc', '--format', 'json').splitlines()]
    return {row['Repository'] + ':' + row['Tag']: row['ID'] for row in images}
def archive_state():
    result = {}
    for path in (repo / 'outputs/release').rglob('*.tar.gz'):
        stat = path.stat()
        result[str(path.relative_to(repo))] = [stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns]
    return result
def evidence():
    authority = old / 'zac2026_lifemate_solution1.tar.gz.DELETED.json'
    retirement = load(authority)
    assert 'user approved deletion 15/11 15:13' in retirement['reason']
    assert 'superseded by S1 v24 c21-013' in retirement['reason']
    assert load(old / 'image-receipt.json')['image_id'] == image_id
    assert not (old / 'zac2026_lifemate_solution1.tar.gz').exists()
    return sha(authority)
def idle():
    assert not run('ps', '-q').strip()
    assert not (repo / 'outputs/handoff/mac-model.lockdir').exists()
    assert not (repo / 'outputs/handoff/disk-cleanup.lockdir').exists()
idle()
authority_pin = evidence()
if args.action == 'prepare':
    out.mkdir()
    current = inventory()
    assert current[tag] == image_id
    assert [key for key, value in current.items() if value == image_id] == [tag]
    info = json.loads(run('image', 'inspect', image_id))[0]
    containers = run('ps', '-aq', '--filter', 'ancestor=' + image_id).splitlines()
    assert len(containers) == 1
    container = json.loads(run('inspect', containers[0]))[0]
    assert container['Image'] == image_id and not container['State']['Running']
    assert container['Name'] == '/lifemate-v22-solution1-cpu3-oom-01'
    assert container['State']['ExitCode'] == 137
    save(out / 'legacy-container-inspect.json', container)
    log = subprocess.run(['docker', 'logs', containers[0]], capture_output=True, text=True, timeout=60)
    assert log.returncode == 0
    (out / 'legacy-container.log').write_text(log.stdout + log.stderr)
    expected = dict(current); del expected[tag]
    assert len(expected) == 16
    for required in ('lifemate:v27-s1b-real-code-f5c1646-wplall-e4',
        'lifemate:v24-s1-c21-013-f5c1646-wplall-e4-payloadfix',
        'lifemate:v27-s3-vk2-staging-not-for-submission', 'lifemate:v27-s2pre-vk2-final',
        'lifemate-runtime:v21-qwen3-2507'):
        assert required in expected
    plan = {'time': now(), 'authority_sha256': authority_pin, 'image_id': image_id,
        'image_tag': tag, 'image_inspect': info, 'remove_container_id': container['Id'],
        'container_inspect_sha256': sha(out / 'legacy-container-inspect.json'),
        'container_log_sha256': sha(out / 'legacy-container.log'), 'protected_images': expected,
        'protected_archives': archive_state(), 'old_release_sha256': sha(old / 'context/release.json'),
        'restore': 'Legacy c1178+ASR2 is superseded. Rebuild if needed from retained v22-solution1 context/training_code and pinned v22b-release-cuda20-s1-01-llm-export plus v7-b-asr2-export-fp16-01 sources; match model hashes in retained release.json. Exact retired image bytes are not promised.',
        'script_sha256': sha(Path(__file__)), 'image_approved': False}
    save(out / 'plan.json', plan)
    print(json.dumps({'status': 'EXACT_RETIRED_IMAGE_PLAN', 'image': image_id, 'protected_images': 16}))
elif args.action in {'check', 'postcheck'}:
    plan = load(out / 'plan.json')
    assert plan['authority_sha256'] == authority_pin and plan['script_sha256'] == sha(Path(__file__))
    assert plan['image_id'] == image_id and plan['image_tag'] == tag
    assert sha(old / 'context/release.json') == plan['old_release_sha256']
    assert sha(out / 'legacy-container-inspect.json') == plan['container_inspect_sha256']
    assert sha(out / 'legacy-container.log') == plan['container_log_sha256']
    assert archive_state() == plan['protected_archives']
    expected = dict(plan['protected_images'])
    if args.action == 'check':
        expected[tag] = image_id
        assert json.loads(run('inspect', plan['remove_container_id']))[0] == load(out / 'legacy-container-inspect.json')
    else:
        assert not run('ps', '-aq', '--filter', 'ancestor=' + image_id).strip()
        assert load(out / 'execution.json')['plan_sha256'] == sha(out / 'plan.json')
    assert inventory() == expected
    report = {'time': now(), 'verdict': 'GO', 'separate_checker': True,
        'scope': 'Exact superseded v22 image cleanup only; current S1/S1b/S3/S2/runtime and archives preserved.',
        'plan_sha256': sha(out / 'plan.json'), 'protected_image_count': 16,
        'protected_archive_count': len(plan['protected_archives']), 'free_gib': shutil.disk_usage(repo).free / 2**30,
        'image_approved': False}
    save(out / ('precheck.json' if args.action == 'check' else 'postcheck.json'), report)
    if args.action == 'postcheck':
        save(repo / 'outputs/handoff/v22/C/v27C-retired-v22-image-cleanup-v279.json', report)
    print(json.dumps(report))
else:
    plan, review = load(out / 'plan.json'), load(out / 'precheck.json')
    assert review['verdict'] == 'GO' and review['separate_checker']
    assert review['plan_sha256'] == sha(out / 'plan.json')
    assert 0 <= (datetime.fromisoformat(now()) - datetime.fromisoformat(review['time'])).total_seconds() < 600
    assert plan['authority_sha256'] == authority_pin and plan['script_sha256'] == sha(Path(__file__))
    expected = dict(plan['protected_images']); expected[tag] = image_id
    assert inventory() == expected and archive_state() == plan['protected_archives']
    assert json.loads(run('inspect', plan['remove_container_id']))[0] == load(out / 'legacy-container-inspect.json')
    lock = repo / 'outputs/handoff/disk-cleanup.lockdir'
    lock.mkdir()
    try:
        save(lock / 'owner.json', {'time': now(), 'pid': os.getpid(), 'lane': 'A', 'operation': str(out.relative_to(repo))})
        before = shutil.disk_usage(repo).free
        save(out / 'started.json', {'time': now(), 'free_before_bytes': before})
        save(old / 'legacy-image.DELETED.json', {'time': now(), 'image_id': image_id, 'image_tag': tag,
            'status': 'REMOVAL_STARTED', 'plan_sha256': sha(out / 'plan.json'), 'restore': plan['restore']})
        with (out / 'remove.log').open('x') as log:
            subprocess.run(['docker', 'rm', plan['remove_container_id']], stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
            subprocess.run(['docker', 'image', 'rm', tag], stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
        assert inventory() == plan['protected_images'] and archive_state() == plan['protected_archives']
        after = shutil.disk_usage(repo).free
        save(out / 'execution.json', {'time': now(), 'status': 'EXACT_RETIRED_IMAGE_REMOVED',
            'plan_sha256': sha(out / 'plan.json'), 'free_before_bytes': before, 'free_after_bytes': after,
            'observed_free_delta_bytes': after - before, 'protected_model_files_mutated': False})
        print(json.dumps({'status': 'EXACT_RETIRED_IMAGE_REMOVED', 'free_gib': after / 2**30,
                          'observed_delta_gib': (after - before) / 2**30}))
    finally:
        (lock / 'owner.json').unlink(missing_ok=True)
        lock.rmdir()
