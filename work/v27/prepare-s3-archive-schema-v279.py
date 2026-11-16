"""Create separate S3 checker copies with the already diagnosed full-config binding."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
here = repo / 'work/v27/checker'
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
sources = {name: sha(here / name) for name in ('s3-k3-import-v279.py', 's3-content-v279.py',
           's3-final-v279r.py', 's2-content-v279r.py', 'archive_config_v279.py')}
outputs = {}

def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)

text = (here / 's3-k3-import-v279.py').read_text()
text = replace_once(text, 'from zoneinfo import ZoneInfo\n', 'from zoneinfo import ZoneInfo\nfrom archive_config_v279 import bound_config, verify_loaded_config\n')
text = replace_once(text, 'missing = [str(p.relative_to(repo)) for p in required if not p.exists()]',
    "config_path = repo / 'work/v27/archive-config-v279/S3-config.json'\nmissing = [str(p.relative_to(repo)) for p in required + [config_path] if not p.exists()]")
text = replace_once(text, 'request,built,producer,raw,k5 = [load(p) for p in required]',
    'request,built,producer,raw,k5 = [load(p) for p in required]\narchive_config = bound_config(config_path, raw)')
text = replace_once(text, "assert image['RootFS']['Layers'] == raw['image_config']['rootfs']['diff_ids']\nassert image['Config'] == raw['image_config']['config']", 'verify_loaded_config(image, archive_config)')
text = replace_once(text, "'loaded_image_sha256':sha(image_path),'load_log_sha256':sha(load_log),", "'loaded_image_sha256':sha(image_path),'load_log_sha256':sha(load_log),\n          'archive_config':str(config_path.relative_to(repo)),'archive_config_sha256':sha(config_path),")
outputs['s3-k3-import-v279r.py'] = text
text = (here / 's2-content-v279r.py').read_text().replace('S2', 'S3').replace('v26-s2-pre/context-v279', 'v27-s3/context-v278')
text = replace_once(text, 'missing = [str(p.relative_to(REPO)) for p in required if not p.exists()]',
    "config_paths = [REPO / 'work/v27/archive-config-v279/S3-config.json', REPO / 'work/v27/archive-config-v279/S1b-config.json']\n    missing = [str(p.relative_to(REPO)) for p in required + config_paths if not p.exists()]")
outputs['s3-content-v279r.py'] = text
text = (here / 's3-final-v279r.py').read_text()
text = replace_once(text, 'from zoneinfo import ZoneInfo\n', 'from zoneinfo import ZoneInfo\nfrom archive_config_v279 import bound_config, verify_loaded_config\n')
text = replace_once(text, "'raw': croot / 'v27C-S3-tar-independent-raw.json',", "'raw': croot / 'v27C-S3-tar-independent-raw.json',\n        'archive_config': REPO / 'work/v27/archive-config-v279/S3-config.json',")
text = replace_once(text, "raw, archive, built = records['raw'], records['archive'], records['built']", "raw, archive, built = records['raw'], records['archive'], records['built']\n    archive_config = bound_config(required['archive_config'], raw)\n    assert records['import']['archive_config_sha256'] == sha(required['archive_config'])")
text = replace_once(text, "assert image['Config'] == loaded['Config'] == raw['image_config']['config']\n    assert image['RootFS']['Layers'] == loaded['RootFS']['Layers'] == raw['image_config']['rootfs']['diff_ids']", 'verify_loaded_config(image, archive_config)\n    verify_loaded_config(loaded, archive_config)')
outputs['s3-final-v279rr.py'] = text
for name, text in outputs.items():
    compile(text, str(here / name), 'exec')
    assert not (here / name).exists()
for name, text in outputs.items():
    with (here / name).open('x') as stream:
        stream.write(text)
assert sources == {name: sha(here / name) for name in sources}
record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
          'status': 'PREPARED_REQUIRES_SEPARATE_CHECKER', 'originals_sha256': sources,
          'outputs_sha256': {name: sha(here / name) for name in outputs},
          'image_approved': False, 'C4_approved': False, 'inference_changed': False}
target = repo / 'work/v27/s3-archive-schema-prepared-v279.json'
with target.open('x') as stream:
    json.dump(record, stream, indent=2)
    stream.write('\n')
print(json.dumps(record))
