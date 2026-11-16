"""Resume only missing train clips with the retained external Zipformer."""
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

sys.path[:0] = ['src', 'scripts']
from lifemate.asr import audio_path, audio_references
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json

root = Path(os.environ['LIFEMATE_DATA_ROOT'])
model = Path('outputs/model-research/Zipformer-30M-RNNT-6000h')
out = Path('outputs/handoff/v20/v21-zipformer-train')
out.mkdir(parents=True, exist_ok=True)
assert not (out / 'complete.json').exists(), 'Never repeat a completed transcription'
assert shutil.disk_usage('.').free >= 60 * 2**30
manifest = json.loads((model / 'v20-download-manifest.json').read_text())
assert manifest['license'] == 'cc-by-nc-nd-4.0'
for name, expected in manifest['files_sha256'].items():
    with (model / name).open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == expected
rows = read_jsonl(root / 'train/train.jsonl')
assert len(rows) == 1545 and all(r['id'].startswith('train_') for r in rows)
refs = sorted({ref for row in rows for ref in audio_references(row)})
old = json.loads(Path('outputs/handoff/v20/asr-screen/Zipformer-30M-RNNT-6000h/transcripts.json').read_text())
cache = {}
for sample in old:
    for r in sample['asr_segments']:
        if r['audio'] in cache:
            assert cache[r['audio']]['text'] == r['text']
        cache[r['audio']] = r
assert len(cache) == 534 and set(cache) <= set(refs)
prediction = out / 'transcripts.jsonl'
if prediction.exists():
    for row in [json.loads(line) for line in prediction.read_text().splitlines()]:
        assert row['audio'] not in cache and row['audio'] in refs
        cache[row['audio']] = row
lock = Path('outputs/handoff/mac-model.lockdir')
lock.mkdir()
atomic_json(lock / 'owner.json', {'session': 'V21', 'pid': os.getpid(), 'job': 'v21-zipformer-train', 'started': time.time()})
started = time.monotonic()
try:
    import sherpa_onnx
    import soundfile as sf
    recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(model / 'encoder-epoch-20-avg-10.onnx'),
        decoder=str(model / 'decoder-epoch-20-avg-10.onnx'),
        joiner=str(model / 'joiner-epoch-20-avg-10.onnx'),
        tokens=str(model / 'tokens.txt'), num_threads=4, model_type='zipformer2')
    with prediction.open('a') as stream:
        for ref in refs:
            if ref in cache:
                continue
            if time.monotonic() - started > 2400:
                raise TimeoutError('Preserve partial transcripts; resume missing clips only')
            tick = time.monotonic()
            samples, rate = sf.read(audio_path(root, 'train', ref), dtype='float32')
            if samples.ndim > 1:
                samples = samples.mean(axis=1)
            state = recognizer.create_stream()
            state.accept_waveform(rate, samples)
            recognizer.decode_stream(state)
            record = {'audio': ref, 'text': state.result.text.strip(), 'elapsed_seconds': time.monotonic()-tick}
            stream.write(json.dumps(record, ensure_ascii=False) + '\n')
            stream.flush()
            cache[ref] = record
            if len(cache) % 100 == 0:
                atomic_json(out / 'progress.json', {'completed': len(cache), 'total': len(refs), 'reused': 534, 'seconds': time.monotonic()-started})
                print(json.dumps({'completed': len(cache), 'total': len(refs)}), flush=True)
    atomic_json(out / 'complete.json', {'status': 'complete', 'total': len(refs), 'reused': 534, 'new': len(refs)-534, 'model': manifest, 'seconds': time.monotonic()-started, 'training_sources_filtered_separately': True})
    print(json.dumps({'complete': True, 'clips': len(refs), 'reused': 534}), flush=True)
finally:
    owner = json.loads((lock / 'owner.json').read_text())
    if owner['pid'] == os.getpid():
        (lock / 'owner.json').unlink()
        lock.rmdir()
