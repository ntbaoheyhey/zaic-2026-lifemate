import hashlib, json, sys, tempfile
from pathlib import Path
release = Path('/release')
sys.path[:0] = [str(release), str(release/'package/scripts'), str(release/'package/src')]
from cuda_release_entrypoint import verify_runtime
from submission_entrypoint import verify_package, input_layout, runtime_root
from lifemate.asr import audio_path, audio_references
from lifemate.data import read_jsonl
meta = json.loads((release/'release.json').read_text())
runtime = verify_runtime(meta['runtime'], structural=True)
package = verify_package(release/'package')
assert package['requires_model_download'] is False
assert hashlib.sha256((release/'package/package.json').read_bytes()).hexdigest() == meta['package_sha256']
layout = input_layout('/input', 'public_test')
rows = read_jsonl(layout['input'])[:3]
assert len(rows) == len({r['id'] for r in rows}) == 3
count = 0
with tempfile.TemporaryDirectory(prefix='v21-best-cpu3-') as temporary:
    root = runtime_root(layout, temporary)
    for row in rows:
        assert not {'label', 'final_state', 'audio_text'} & row.keys()
        for turn in row.get('history', []):
            assert not {'label', 'final_state'} & turn.keys()
            assert turn.get('role') != 'user' or not {'text', 'audio_text'} & turn.keys()
        for name in audio_references(row):
            assert audio_path(root, layout['split'], name).is_file()
            count += 1
print(json.dumps({'structural_smoke':'PASS','samples':3,'audio_references':count,'package_sha256':meta['package_sha256'],'runtime':runtime,'weights_sealed':True,'model_loaded':False,'predictions_written':False,'network':'docker --network none','gpu_smoke_passed':False}))
