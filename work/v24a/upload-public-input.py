"""Upload sealed public-only input while the exact checkpoint transfer finishes; never push."""
from pathlib import Path
source = Path('work/v24a/launch-public.py').read_text()
prefix, rest = source.split('\nkernels=[]\n', 1)
assert 'kernels_push(' not in prefix
exec(compile(prefix, 'public-input-validated-prefix', 'exec'))
source_read = root / 'source-read'
source_read.mkdir(exist_ok=True)
block = "dataset=owner+'/'+jobid+'-input'" + rest.split("dataset=owner+'/'+jobid+'-input'", 1)[1]
block = block.split("save('source-access.json'", 1)[0]
assert 'kernels_push(' not in block and 'edit_claims(' not in block
exec(compile(block, 'private-public-input-upload', 'exec'))
save('input-staged.json', {'time': now().isoformat(), 'job': jobid, 'private': True,
     'group_editor_verified': True, 'worker_read_verified': True, 'gpu_jobs_launched': 0})
print(json.dumps({'job': jobid, 'input_staged': True, 'gpu_jobs_launched': 0}), flush=True)
