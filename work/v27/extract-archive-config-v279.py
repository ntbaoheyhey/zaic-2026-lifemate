"""Retain exact hash-pinned config members without extracting any layer payload."""
import gzip
import hashlib
import json
import tarfile
from datetime import datetime
from pathlib import Path, PurePosixPath
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
out = repo / 'work/v27/archive-config-v279'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
reports = {
    'S2': repo / 'outputs/handoff/v22/C/v27C-S2-tar-independent-raw.json',
    'S1b': repo / 'outputs/handoff/v22/C/analysis-public/v27C-S1b-tar-independent-raw.json',
}
assert not (out / 'receipt.json').exists()
records = {}
for label, report_path in reports.items():
    report = load(report_path)
    archive = repo / report['archive']
    target = out / (label + '-config.json')
    assert not target.exists()
    before = archive.stat()
    config_name = report['manifest']['Config']
    found = []
    with gzip.open(archive, 'rb') as compressed:
        with tarfile.open(fileobj=compressed, mode='r|') as stream:
            for member in stream:
                name = PurePosixPath(member.name)
                assert '..' not in name.parts
                if str(name).lstrip('/') != config_name:
                    continue
                assert member.isfile() and 0 < member.size < 16_000_000
                payload = stream.extractfile(member).read()
                assert len(payload) == member.size
                assert hashlib.sha256(payload).hexdigest() == report['image_config']['sha256']
                parsed = json.loads(payload)
                assert parsed['architecture'] == report['image_config']['architecture'] == 'amd64'
                assert parsed['os'] == report['image_config']['os'] == 'linux'
                assert parsed['rootfs']['type'] == 'layers'
                assert len(parsed['rootfs']['diff_ids']) == report['layer_count']
                assert isinstance(parsed['config'], dict)
                found.append(payload)
        while compressed.read(8 * 1024 * 1024):
            pass
    assert len(found) == 1
    after = archive.stat()
    assert (before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns)
    with target.open('xb') as stream:
        stream.write(found[0])
    records[label] = {'archive': report['archive'], 'archive_sha256': report['sha256'],
                      'archive_md5': report['md5'], 'archive_bytes': before.st_size,
                      'archive_mtime_ns': before.st_mtime_ns, 'archive_inode': before.st_ino,
                      'raw_report': str(report_path.relative_to(repo)), 'raw_report_sha256': sha(report_path),
                      'member': config_name, 'config': str(target.relative_to(repo)), 'config_sha256': sha(target),
                      'layers': len(parsed['rootfs']['diff_ids'])}
    print(json.dumps({'label': label, 'status': 'EXACT_CONFIG_RETAINED', 'layers': records[label]['layers']}), flush=True)
record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
          'status': 'SUPPLEMENTARY_CONFIG_BYTES', 'records': records,
          'archive_changed': False, 'layers_extracted': 0, 'ship_approved': False}
with (out / 'receipt.json').open('x') as stream:
    json.dump(record, stream, indent=2)
    stream.write('\n')
