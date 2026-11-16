"""Retain the exact s82 config member only after its independently scanned archive exists."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[5]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s82', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import argparse
import gzip
import hashlib
import json
import re
import tarfile
from datetime import datetime
from pathlib import Path, PurePosixPath
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parents[5]


def extract_config(archive, report):
    member_name = report['manifest']['Config']
    digest = report['image_config']['sha256']
    assert member_name == 'blobs/sha256/' + digest and re.fullmatch('[0-9a-f]{64}', digest)
    found = []
    before = archive.stat()
    with gzip.open(archive, 'rb') as compressed:
        with tarfile.open(fileobj=compressed, mode='r|') as stream:
            for member in stream:
                path = PurePosixPath(member.name)
                assert not path.is_absolute() and '..' not in path.parts
                if str(path) != member_name:
                    continue
                assert member.isfile() and 0 < member.size < 16_000_000
                payload = stream.extractfile(member).read()
                assert len(payload) == member.size and hashlib.sha256(payload).hexdigest() == digest
                config = json.loads(payload)
                assert config['architecture'] == report['image_config']['architecture'] == 'amd64'
                assert config['os'] == report['image_config']['os'] == 'linux'
                assert config['rootfs']['type'] == 'layers'
                layers = config['rootfs']['diff_ids']
                assert len(layers) == report['layer_count']
                assert all(re.fullmatch(r'sha256:[0-9a-f]{64}', item) for item in layers)
                assert isinstance(config['config'], dict)
                found.append(payload)
        while compressed.read(8 * 1024 * 1024):
            pass
    after = archive.stat()
    assert (before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns)
    assert len(found) == 1
    return found[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    raw_path = REPO / 'outputs/handoff/v22/C/v27C-s82-tar-independent-raw.json'
    if not raw_path.exists():
        print(json.dumps({'status': 'AWAIT_s82_RAW_ARCHIVE_SCAN', 'mutated': False, 'ship_approved': False}))
        return 2 if args.execute else 0
    raw = json.loads(raw_path.read_text())
    archive = (REPO / raw['archive']).resolve()
    assert archive.parent == REPO / 'outputs/release/v28-s82/final-build-v279'
    assert raw['checksums_match'] and raw['gzip_crc'] == 'PASS'
    assert archive.stat().st_size == raw['archive_bytes']
    if not args.execute:
        print(json.dumps({'status': 'READY_FOR_SUPPLEMENTARY_CONFIG', 'mutated': False, 'ship_approved': False}))
        return 0
    target = REPO / 'work/v27/archive-config-v279/s82-config.json'
    receipt_path = target.with_name('s82-config-receipt.json')
    assert not target.exists() and not receipt_path.exists(), 'Preserve prior extraction'
    payload = extract_config(archive, raw)
    with target.open('xb') as stream:
        stream.write(payload)
    record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
              'status': 'SUPPLEMENTARY_CONFIG_BYTES', 'raw_report': str(raw_path.relative_to(REPO)),
              'raw_report_sha256': hashlib.sha256(raw_path.read_bytes()).hexdigest(),
              'archive': raw['archive'], 'archive_md5': raw['md5'], 'archive_sha256': raw['sha256'],
              'member': raw['manifest']['Config'], 'config': str(target.relative_to(REPO)),
              'config_sha256': hashlib.sha256(payload).hexdigest(), 'layers_extracted': 0,
              'archive_changed': False, 'ship_approved': False}
    with receipt_path.open('x') as stream:
        json.dump(record, stream, indent=2)
        stream.write('\n')
    print(json.dumps(record))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
