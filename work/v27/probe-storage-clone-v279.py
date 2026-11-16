"""Check native metadata-only behavior using a tiny scratch data file."""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from storage_clone_v279 import copy_metadata_only, digest, identity, metadata, native_clone

repo = Path(__file__).resolve().parents[2]
out = repo / 'work/v27/storage-clone-probe-v279'
out.mkdir()
original = repo / 'outputs/release/v26-s2-pre/context-v279/package/models/asr/model.safetensors'
before = {'identity': identity(original), 'metadata': metadata(original)}
fixture = out / 'fixture.bin'
fixture.write_bytes(bytes(range(256)) * 256)
clone = out / 'clone.bin'
native_clone(fixture, clone)
source_before = {'identity': identity(fixture), 'metadata': metadata(fixture), 'sha256': digest(fixture)}
copy_metadata_only(original, clone)
assert clone.stat().st_size == 65536 and digest(clone) == source_before['sha256']
assert metadata(clone) == before['metadata']
assert {'identity': identity(original), 'metadata': metadata(original)} == before
assert {'identity': identity(fixture), 'metadata': metadata(fixture), 'sha256': digest(fixture)} == source_before
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
          'status': 'TINY_METADATA_CLONE_PRODUCED_CHECKER_PENDING',
          'original': str(original.relative_to(repo)), 'original_before': before,
          'fixture_sha256': source_before['sha256'], 'clone_sha256': digest(clone),
          'fixture_bytes': 65536, 'clone_metadata': metadata(clone), 'model_mutated': False,
          'implementation_sha256': digest(repo / 'work/v27/storage_clone_v279.py')}
(out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'status': report['status'], 'fixture_bytes': report['fixture_bytes'], 'model_mutated': False}))
