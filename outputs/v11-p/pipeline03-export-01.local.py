"""Export the retained image only after the sole old tar is remotely verified."""
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import time
from pathlib import Path
from autopilot_state import atomic_write, now

root = Path('outputs/release/pipeline-03')
archive = root / 'pipeline-03-main-mmr.tar'
partial = root / 'pipeline-03-main-mmr.tar.partial'
receipt = root / 'archive-verification-01.json'
runfile = Path('outputs/v11-p/pipeline03-export-01.json')
tag = 'lifemate:pipeline-03-main-mmr'
lock = Path('outputs/handoff/disk-cleanup.lockdir')
mac = Path('outputs/handoff/mac-model.lockdir')
meta = {'started_at': now(), 'pid': os.getpid(), 'status': 'preflight'}
owned = False
child = None

def active():
    assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused'], 'User paused'
    assert shutil.disk_usage('.').free >= 200 * 2**30, 'Disk below normal threshold'

assert not runfile.exists() and not receipt.exists()
assert not archive.exists() and not partial.exists()
active()
backup = json.loads(Path('outputs/backup/pipeline02-drive-chunks-02/state.json').read_text())
assert backup['status'] == 'complete-original-retired' and backup['delete_original']
assert backup['verified_chunks'] == backup['chunks'] == 137
assert not Path(backup['source']).exists()
assert Path(backup['source_tombstone']).is_file()
assert not list(Path('outputs/release').glob('*/*.tar'))
assert not mac.exists()
verification = json.loads((root / 'verification.json').read_text())
assert verification['structural_smoke']['structural_smoke'] == 'PASS'
assert not verification['gpu_container_inference_tested']
try:
    lock.mkdir()
    owned = True
    assert not mac.exists()
    atomic_write('outputs/handoff/disk-cleanup.json', {
        'by': 'P', 'pid': os.getpid(), 'started': now(),
        'scope': 'Export verified pipeline03 image; oldtar backup complete; no model inference'})
    atomic_write(runfile, meta)
    inspected = json.loads(subprocess.check_output(['docker', 'image', 'inspect', tag], text=True, timeout=15))[0]
    assert inspected['Id'] == verification['image']['Id']
    assert inspected['Architecture'] == 'amd64' and inspected['Os'] == 'linux'
    meta.update(status='exporting', image_id=inspected['Id'])
    atomic_write(runfile, meta)
    with Path('outputs/v11-p/pipeline03-export-01.log').open('x') as log:
        child = subprocess.Popen(['nice', '-n', '19', 'docker', 'save', '-o', str(partial), tag],
                                 stdout=log, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 1200
        while child.poll() is None:
            active()
            assert time.monotonic() < deadline, 'Export deadline exceeded'
            time.sleep(2)
        assert child.returncode == 0, child.returncode
    meta['status'] = 'verifying-archive'
    atomic_write(runfile, meta)
    active()
    blob_hashes = {}
    with tarfile.open(partial, 'r:') as tf:
        members = tf.getmembers()
        assert len({m.name for m in members}) == len(members)
        manifests = json.load(tf.extractfile('manifest.json'))
        assert len(manifests) == 1
        manifest = manifests[0]
        assert manifest['RepoTags'] == [tag]
        config_name = manifest['Config']
        assert config_name == 'blobs/sha256/' + inspected['Id'].split(':')[1]
        for member in members:
            if member.isfile() and member.name.startswith('blobs/sha256/'):
                active()
                with tf.extractfile(member) as stream:
                    actual = hashlib.file_digest(stream, 'sha256').hexdigest()
                assert member.name == 'blobs/sha256/' + actual, member.name
                blob_hashes[member.name] = actual
        assert config_name in blob_hashes
        assert all(layer in blob_hashes for layer in manifest['Layers'])
        config = json.load(tf.extractfile(config_name))
        assert config['architecture'] == 'amd64' and config['os'] == 'linux'
        layer_diff_ids = {}
        for name in dict.fromkeys(manifest['Layers']):
            active()
            with tf.extractfile(name) as stream:
                header = stream.read(2)
            with tf.extractfile(name) as stream:
                if header == b'\x1f\x8b':
                    with gzip.GzipFile(fileobj=stream) as unpacked:
                        diff_id = hashlib.file_digest(unpacked, 'sha256').hexdigest()
                else:
                    diff_id = hashlib.file_digest(stream, 'sha256').hexdigest()
            layer_diff_ids[name] = 'sha256:' + diff_id
        assert config['rootfs']['diff_ids'] == [layer_diff_ids[n] for n in manifest['Layers']]
    full_sha, full_md5 = hashlib.sha256(), hashlib.md5()
    with partial.open('rb') as stream:
        while block := stream.read(8 * 1024**2):
            active()
            full_sha.update(block)
            full_md5.update(block)
    size = partial.stat().st_size
    active()
    os.replace(partial, archive)
    result = {'time': now(), 'archive': str(archive), 'bytes': size,
              'sha256': full_sha.hexdigest(), 'md5': full_md5.hexdigest(),
              'image_id': inspected['Id'], 'tag': tag, 'architecture': 'linux/amd64',
              'unique_blobs_sha256_verified': len(blob_hashes), 'layer_references': len(manifest['Layers']),
              'config_and_layers_match_image': True, 'uncompressed_layer_diff_ids_verified': True,
              'old_tar_backup_state': 'outputs/backup/pipeline02-drive-chunks-02/state.json',
              'source_verification': 'outputs/release/pipeline-03/verification.json',
              'public_submission': 'outputs/submissions/pipeline-03-mmr-01/submission.jsonl',
              'gpu_container_inference_tested': False, 'A30_measured': False,
              'final_candidate': False, 'status': 'archive-byte-integrity-PASS',
              'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    atomic_write(receipt, result)
    meta.update(status='complete', archive=str(archive), sha256=result['sha256'], bytes=size)
except BaseException as exc:
    meta.update(status='error-review-required', error=type(exc).__name__ + ': ' + str(exc))
    if child is not None and child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=15)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
    raise
finally:
    meta['finished_at'] = now()
    atomic_write(runfile, meta)
    if owned:
        lock.rmdir()
    print(json.dumps(meta), flush=True)
