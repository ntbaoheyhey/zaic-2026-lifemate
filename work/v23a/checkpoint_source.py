"""Resolve a byte-identical private dataset transport for an owned checkpoint."""
import hashlib
import json
from pathlib import Path


def transfer_for(parent, checkpoint=None, *, inference=False):
    path = Path('work/v23a') / (parent + '-checkpoint-transfer') / 'transfer.json'
    if inference and not path.exists():
        path = Path('work/v23a') / (parent + '-checkpoint-public') / 'transfer.json'
    if not path.exists():
        return None
    record = json.loads(path.read_text())
    assert record['parent_job'] == parent
    assert record['private'] and record['group_editor_verified']
    assert record['local_weight_file_written'] is False
    if checkpoint is not None:
        assert record['checkpoint'] == checkpoint
    collected = Path('outputs/kaggle') / parent / 'collected'
    prefix = 'fit/checkpoints/' + record['checkpoint'] + '/'
    receipt = json.loads((collected / prefix / 'resume-receipt.json').read_text())
    assert receipt['next_position'] == record['next_position']
    pins = {prefix + name: pin for name, pin in receipt['files_sha256'].items()}
    if record.get('purpose') == 'inference':
        assert inference and record['optimizer_included'] is False
        del pins[prefix + 'optimizer.pt']
    for name in ['fit/latest.json', 'fit/input-provenance.json', prefix + 'resume-receipt.json']:
        pins[name] = hashlib.sha256((collected / name).read_bytes()).hexdigest()
    files = record['files']
    assert len(files) == len(pins) == len({r['file'] for r in files})
    assert {r['file']: r['sha256'] for r in files} == pins
    assert all(r['matches_parent_checkpoint'] and not r['local_weight_file_written'] for r in files)
    return record


def verify_dataset(api, record, destination, name, pin, metadata):
    """Read a small pinned file from the exact private dataset version."""
    ref = record['dataset_ref']
    with api.build_kaggle_client() as client:
        meta = metadata(client, {'kind': 'datasets', 'ref': ref})
        assert meta['isPrivate'] and meta['id'] == record['dataset_id']
        assert meta['currentVersionNumber'] == 1
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    stored_name = record.get('storage_paths', {}).get(name, name)
    api.dataset_download_file(ref, stored_name, path=destination, quiet=True, unzip=True)
    candidates = [p for p in destination.rglob(Path(name).name) if p.is_file()]
    assert any(hashlib.sha256(p.read_bytes()).hexdigest() == pin for p in candidates)
    return ref
