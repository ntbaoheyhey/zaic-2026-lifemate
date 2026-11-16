"""Compare the pulled notebook encoding to the launch pin without exposing source."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
dest = root/'work/v27/f5-original-notebook-v1'
path = dest/'notebook.ipynb/zaic26-v22a-f5-seg02-r02.ipynb'
ready = json.loads((root/'outputs/kaggle/v22a-f5-seg02-r02/launch/kernel-ready.json').read_text())
raw = path.read_bytes()
obj = json.loads(raw)
matched = []
for indent in (None, 1, 2, 4):
    for sort in (False, True):
        for ascii_only in (False, True):
            for trailing in ('', '\n'):
                value = (json.dumps(obj, indent=indent, sort_keys=sort, ensure_ascii=ascii_only)+trailing).encode()
                if hashlib.sha256(value).hexdigest() == ready['notebook_sha256']:
                    matched.append({'indent': indent, 'sort_keys': sort, 'ensure_ascii': ascii_only, 'trailing_newline': bool(trailing)})
                    target = dest/'exact-launch-notebook.ipynb'
                    if target.exists():
                        assert target.read_bytes() == value
                    else:
                        target.write_bytes(value)
result = {'raw_source_sha256': hashlib.sha256(raw).hexdigest(), 'expected_launch_sha256': ready['notebook_sha256'],
          'keys': list(obj), 'cell_types': [c['cell_type'] for c in obj['cells']], 'encoding_matches': matched}
(dest/'encoding-diagnosis.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
old_path = root/'outputs/handoff/v22/C/reproduction-dossier/stages/v22a-f5-fri-seg01-r02/notebook.ipynb'
old = json.loads(old_path.read_text())
comparison = {'remote_metadata': obj['metadata'], 'old_metadata': old['metadata'],
              'remote_cell_keys': list(obj['cells'][0]), 'old_cell_keys': list(old['cells'][0]),
              'source_lengths': [len(''.join(x['cells'][0]['source'])) for x in (old,obj)]}
print(json.dumps(comparison))
remote_code = ''.join(obj['cells'][0]['source'])
old_code = ''.join(old['cells'][0]['source'])
import difflib
changes = list(difflib.unified_diff(old_code.splitlines(), remote_code.splitlines(), n=1))
print('\n'.join(changes[:100]))
control=root/'work/v22/wave1/upload-staging/v225-f5-s2-240d949761c2'
old_plan=old_path.with_name('v22-plan.json').read_bytes()
hash_file=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
reconstructed=old_path.read_bytes()
substitutions={
    b'f28a42ae812e928bb3e2fb48724125d840e59ed6219426517a7f107978f206b5':hash_file(control/'v22-plan.zlib').encode(),
    hashlib.sha256(old_plan).hexdigest().encode():ready['plan_sha256'].encode(),
    b'b6bf1fc726447e6c157f698a79717a1a60000b01eb0edd85b4ddc523a7afbc8c':hash_file(control/'v22-worker.py').encode(),
    b'19902':b'39560', b'19942':b'39600'}
for before,after in substitutions.items():
    assert reconstructed.count(before)==1
    reconstructed=reconstructed.replace(before,after)
rebuilt_obj=json.loads(reconstructed)
print(json.dumps({'reconstructed_sha256':hashlib.sha256(reconstructed).hexdigest(),
    'code_identical': ''.join(rebuilt_obj['cells'][0]['source'])==remote_code,
    'source_types':[type(x['cells'][0]['source']).__name__ for x in (rebuilt_obj,obj)],
    'non_source_cell_equal':{k:v for k,v in rebuilt_obj['cells'][0].items() if k!='source'}=={k:v for k,v in obj['cells'][0].items() if k!='source'},
    'metadata_equal':rebuilt_obj['metadata']==obj['metadata']}))
rebuilt_obj['cells'][0]['source']=''.join(rebuilt_obj['cells'][0]['source'])
normalized_remote=json.loads(raw)
normalized_remote['cells'][0]['source']=''.join(normalized_remote['cells'][0]['source'])
assert rebuilt_obj==normalized_remote, 'Reconstruction must match raw version1 notebook semantics'
assert hashlib.sha256(reconstructed).hexdigest()==ready['notebook_sha256'], 'Exact launch bytes required'
target=dest/'exact-launch-notebook.ipynb'
assert not target.exists()
target.write_bytes(reconstructed)
(dest/'exact-launch-receipt.json').write_text(json.dumps({'status':'EXACT_LAUNCH_BYTES_RECOVERED',
    'expected_sha256':ready['notebook_sha256'],'actual_sha256':hash_file(target),
    'remote_source_sha256':hash_file(path),'remote_version':1,'remote_semantically_identical':True,
    'substitutions':'Three pinned input hashes and two hard-wall constants, verified against pulled version1'},indent=2)+'\n')
print('EXACT_LAUNCH_BYTES_RECOVERED')
