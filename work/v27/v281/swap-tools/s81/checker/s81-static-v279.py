"""Independently inspect the sealed s81 context and exact image without loading models."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[6]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s81', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import argparse
import hashlib
import json
import math
import re
import struct
import subprocess
from collections import Counter
from datetime import datetime
from itertools import pairwise
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[6]
out = repo/'outputs/release/v28-s81'
context = out/'context-v279'
bus = repo/'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def headers(directory,declared):
    seen,count,dtypes,files = set(),0,Counter(),[]
    for path in sorted(directory.glob('*.safetensors')):
        with path.open('rb') as stream:
            first = stream.read(8)
            length = struct.unpack('<Q',first)[0]
            assert 0<length<32*1024*1024
            raw = stream.read(length)
        record,spans = json.loads(raw),[]
        size = path.stat().st_size
        for name,tensor in record.items():
            if name == '__metadata__':
                continue
            assert name not in seen
            seen.add(name)
            assert tensor['dtype'] == 'F16'
            shape = tensor['shape']
            assert all(type(value) is int and value>=0 for value in shape)
            start,end = tensor['data_offsets']
            assert 0<=start<=end<=size-8-length and end-start == 2*math.prod(shape)
            spans.append((start,end))
            count += math.prod(shape)
            dtypes[tensor['dtype']] += 1
        spans.sort()
        assert spans[0][0] == 0 and spans[-1][1] == size-8-length
        assert all(a[1] == b[0] for a,b in pairwise(spans))
        assert size == declared['files_bytes'][path.name]
        files.append({'name':path.name,'header_sha256':hashlib.sha256(first+raw).hexdigest(),'bytes':size,'tensors':len(spans)})
    assert files and count == declared['parameters_conservative']
    return {'conservative_elements':count,'dtypes':dict(dtypes),'tensors':len(seen),'files':files}

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--execute',action='store_true')
args = parser.parse_args()
required = [bus/'C/v27C-s81-seal-v279.json',out/'final-build-v279/image.json']
missing = [str(p.relative_to(repo)) for p in required if not p.exists()]
if missing:
    print(json.dumps({'status':'AWAIT_SEALED_s81_IMAGE','missing':missing,'mutated':False,'image_approved':False}))
    raise SystemExit(2 if args.execute else 0)
seal,built = [load(p) for p in required]
assert seal['verdict'] == 'GO' and seal['release_sha256'] == built['release_sha256'] == sha(context/'release.json')
manifest = load(context/'release.json')
assert manifest['status'] == 'sealed' and manifest['source_commit'] == seal['source_commit'] == built['source_commit']
if not args.execute:
    print(json.dumps({'status':'READY_FOR_SEALED_STATIC_REVIEW','mutated':False,'image_approved':False}))
    raise SystemExit
target = bus/'C/v27C-s81-static-v279.json'
assert not target.exists()
models = {name:headers(context/'package/models'/name,manifest['models'][name]) for name in ('llm','asr')}
total = sum(item['conservative_elements'] for item in models.values())
assert models['llm']['conservative_elements']<5_000_000_000 and total<6_000_000_000
expected = set(manifest['source_sha256'])|{'release.json'}
for component,model in manifest['models'].items():
    expected.update('package/models/'+component+'/'+name for name in model['files_sha256'])
actual = {str(p.relative_to(context)) for p in context.rglob('*') if p.is_file()}
assert actual == expected and not any(p.is_symlink() for p in context.rglob('*'))
for name,pin in manifest['source_sha256'].items():
    assert sha(context/name) == pin
vk2 = load(bus/'C/v27C-VK2-source.json')
assert vk2['verdict'] == 'GO' and vk2['separate_checker']
for name,pin in vk2['source_sha256'].items():
    if not name.startswith('tests/'):
        assert sha(context/'package'/name) == pin
findings = {'host_paths':[],'data_files':[],'evaluation_ids':[],'notebook_outputs':[]}
scanned = 0
for name in sorted(actual):
    path = context/name
    if name.startswith('package/models/') and (path.suffix == '.safetensors' or path.name == 'tokenizer.json'):
        continue
    raw = path.read_bytes()
    scanned += 1
    if path.suffix.lower() in {'.jsonl','.wav','.flac','.mp3','.m4a','.ogg','.parquet','.csv'}:
        findings['data_files'].append(name)
    if re.search(rb"/(?:Users|Volumes|home)/[^/\s\"']+/",raw) or re.search(rb'[A-Za-z]:\\Users\\',raw):
        findings['host_paths'].append(name)
    if re.search(rb'\b(?:public|private)_[0-9]{3,}\b',raw):
        findings['evaluation_ids'].append(name)
    if path.suffix == '.ipynb' and any(cell.get('outputs') for cell in json.loads(raw).get('cells',[])):
        findings['notebook_outputs'].append(name)
assert not any(findings.values()), findings
image_raw = subprocess.check_output(['docker','image','inspect',built['image_id']])
image = json.loads(image_raw)[0]
assert image['Id'] == built['image_id'] and (image['Os'],image['Architecture']) == ('linux','amd64')
assert image['Config']['WorkingDir'] == '/code' and image['Config']['Cmd'] == ['bash','/code/predict.sh']
assert not image['Config'].get('Entrypoint')
env = dict(value.split('=',1) for value in image['Config']['Env'])
offline = {'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','TOKENIZERS_PARALLELISM':'false','LIFEMATE_DATA_ROOT':'/data'}
assert all(env.get(key) == value for key,value in offline.items())
assert manifest['watchdog_seconds'] == 30 and manifest['internal_seconds'] == 27 and manifest['context_limit']<=16384
config = load(context/'config/controller.json')
flags = config['flags']
assert flags['recover_empty_search'] and flags['date_table'] and not flags['untranslated_fallback'] and config['max_recovery_calls'] == 3
assert sha(context/'config/controller.json') == manifest['source_sha256']['config/controller.json']
image_path = out/'final-build-v279/checker-static-image-inspect.json'
with image_path.open('xb') as stream:
    stream.write(image_raw)
report = {'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'verdict':'GO',
          'scope':'Exact sealed s81 context/header/image-metadata static review only; no model load, tar content classification or final C4 approval.',
          'image_id':image['Id'],'source_commit':manifest['source_commit'],'release_sha256':sha(context/'release.json'),
          'models':models,'conservative_total_elements':total,'LLM_below5B_total_below6B':True,
          'context_files':len(actual),'pinned_source_files_rehashed':len(manifest['source_sha256']),
          'text_files_scanned':scanned,'findings':findings,'symlinks':0,
          'offline_environment':offline,'production_watchdog_seconds':30,'internal_seconds':27,
          'context_limit':manifest['context_limit'],'controller_config':config,
          'image_inspect_sha256':sha(image_path),'VK2_source_checker_sha256':sha(bus/'C/v27C-VK2-source.json'),
          'script_sha256':sha(Path(__file__)),'separate_checker':True,'model_loaded':False,'ship_approved':False}
with target.open('x') as stream:
    json.dump(report,stream,indent=2)
    stream.write('\n')
print(json.dumps({k:report[k] for k in ('verdict','scope','image_id','release_sha256','conservative_total_elements','context_files','ship_approved')}))
