"""One A-owned, version-pinned s83 transfer with byte bounds and verified ASR reuse."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[5]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s83', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import json
import os
import shutil
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from s83_export_contract_v279 import (
    ASR,
    BUS,
    JOB,
    LOCAL,
    REMOTE,
    ROOT,
    evidence,
    load,
    sha,
)
from storage_clone_v279 import identity, native_clone

sys.path[:0] = [str(ROOT / p) for p in ('scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1', '.worktrees/lb/work/v27lb')]
from output_metadata import session_files
from v24_release_collect import verify_model
from v25_collect import authenticate

now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')

def main():
    assert not LOCAL.exists(), 'Never replay a started transfer; preserve partials for diagnosis'
    qualified, terminal, pins = evidence()
    assert 'acc3' in load(BUS / 'LANES.json')['lanes']['M']['accounts']
    asr_record = qualified['models']['asr']
    assert asr_record == load(ASR.parents[2] / 'release.json')['models']['asr']
    clone_check = load(BUS / 'C/v27C-storage-clone-probe-v279.json')
    assert clone_check['verdict'] == 'GO' and clone_check['implementation_sha256'] == sha(ROOT / 'work/v27/storage_clone_v279.py')
    verify_model(ASR, asr_record)
    llm_bytes = sum(qualified['models']['llm']['files_bytes'].values())
    # Planning reserve only. Every actual build/export still needs fresh admission.
    image_reserve = 22 * 2**30
    tar_reserve = int(15.5 * 2**30)
    free = shutil.disk_usage(ROOT).free
    assert free - llm_bytes >= 95 * 2**30
    assert free - llm_bytes - image_reserve >= 95 * 2**30
    assert free - llm_bytes - image_reserve - tar_reserve >= 80 * 2**30
    assert not (ROOT / 'outputs/handoff/disk-cleanup.lockdir').exists()
    lock = ROOT / 'outputs/handoff/mac-model.lockdir'
    lock.mkdir()
    try:
        save(lock / 'owner.json', {'pid': os.getpid(), 'job': JOB, 'operation': 's83-local-transfer', 'time': now()})
        LOCAL.mkdir()
        save(LOCAL / 'started.json', {'time': now(), 'pins': pins, 'account': 'acc3', 'version': 1,
            'free_before_bytes': free, 'download_bytes': llm_bytes, 'image_reserve_bytes': image_reserve, 'tar_reserve_bytes': tar_reserve})
        api = authenticate(ROOT, 'acc3')
        assert str(api.kernels_status(terminal['kernel_slug']).status).split('.')[-1] == 'COMPLETE'
        urls = session_files(api, terminal['kernel_slug'] + '/1')
        for name, size in qualified['models']['llm']['files_bytes'].items():
            remote_name = 'release/package/models/llm/' + name
            assert remote_name in urls
            target = LOCAL / remote_name
            target.parent.mkdir(parents=True, exist_ok=True)
            partial = target.with_name(target.name + '.part')
            assert not target.exists() and not partial.exists()
            assert shutil.disk_usage(ROOT).free - size >= 80 * 2**30
            with requests.get(urls[remote_name], stream=True, timeout=(30, 60)) as response:
                assert response.status_code == 200, f'Output returned HTTP{response.status_code}'
                assert response.headers.get('Content-Length', '').isdecimal()
                assert int(response.headers['Content-Length']) == size
                count = 0
                with partial.open('xb') as stream:
                    for chunk in response.iter_content(chunk_size=4 * 2**20):
                        count += len(chunk)
                        assert count <= size and shutil.disk_usage(ROOT).free >= 80 * 2**30
                        stream.write(chunk)
            assert count == size and sha(partial) == qualified['models']['llm']['files_sha256'][name]
            partial.rename(target)
            print(json.dumps({'time': now(), 'downloaded': name, 'bytes': size}), flush=True)
        clone_rows = []
        for name, pin in asr_record['files_sha256'].items():
            original = ASR / name
            before = identity(original)
            assert sha(original) == pin
            target = LOCAL / 'release/package/models/asr' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            native_clone(original, target)
            assert sha(target) == pin and identity(original) == before
            clone_rows.append({'name': name, 'original': before, 'clone': identity(target), 'sha256': pin})
        for model, record in qualified['models'].items():
            verify_model(LOCAL / 'release/package/models' / model, record)
        (LOCAL / 'release/release.json').write_bytes((REMOTE / 'collected/release/release.json').read_bytes())
        assert sha(LOCAL / 'release/release.json') == pins['release_sha256']
        save(LOCAL / 'collection.json', {'time': now(), 'status': 'LOCAL_TENSORS_PRODUCED_AWAIT_SEPARATE_CHECK',
            'job': JOB, 'pins': pins, 'download_bytes': llm_bytes, 'ASR_clones': clone_rows,
            'free_after_gib': shutil.disk_usage(ROOT).free / 2**30, 'B_files_written': False,
            'claim_mutations': False, 'image_approved': False})
    finally:
        (lock / 'owner.json').unlink()
        lock.rmdir()

if __name__ == '__main__':
    try:
        main()
    except requests.RequestException as error:
        raise RuntimeError('Bounded transfer failed: ' + type(error).__name__) from None
