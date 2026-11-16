import datetime
import hashlib
import json
import math
import pathlib
import struct
import urllib.request

base = pathlib.Path('outputs/v11-p')
out = base / 'research32-semantic-feasibility-01.json'
assert not out.exists()

def read(url, limit, headers=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=25) as r:
        data = r.read(limit + 1)
        if len(data) > limit:
            raise ValueError('Response exceeds bounded read')
        return data, dict(r.headers), r.status

model = 'intfloat/multilingual-e5-small'
api, _, _ = read('https://huggingface.co/api/models/' + model, 2000000)
info = json.loads(api)
revision = info['sha']
config, _, _ = read(f'https://huggingface.co/{model}/resolve/{revision}/config.json', 100000)
readme, _, _ = read(f'https://huggingface.co/{model}/raw/{revision}/README.md', 2000000)
url = f'https://huggingface.co/{model}/resolve/{revision}/model.safetensors'
first, headers, status = read(url, 8, {'Range': 'bytes=0-7'})
assert status == 206 and headers.get('Content-Range', headers.get('content-range', '')).startswith('bytes 0-7/')
size = struct.unpack('<Q', first)[0]
assert 0 < size < 2000000
raw, headers, status = read(url + '?header=1', size, {'Range': f'bytes=8-{7+size}'})
assert status == 206
header = json.loads(raw)
tensors = {k: v for k, v in header.items() if k != '__metadata__'}
count = sum(math.prod(v['shape']) for v in tensors.values())
prior = json.loads(pathlib.Path('outputs/release/pipeline-02/tensor-audit.json').read_text())
for name, data in [('config', config), ('header', raw)]:
    path = base / f'research32-embedding-{name}-01.json'
    assert not path.exists()
    path.write_bytes(data)
report = {
    'time': datetime.datetime.now().astimezone().isoformat(),
    'research': 'P11-Research32', 'model': model, 'revision': revision,
    'source_url': f'https://huggingface.co/{model}/tree/{revision}',
    'license': info.get('cardData', {}).get('license'),
    'config': json.loads(config), 'tensors': len(tensors), 'parameters': count,
    'header_bytes': size, 'downloaded_model_weight_bytes': 0,
    'header_sha256': hashlib.sha256(raw).hexdigest(),
    'config_sha256': hashlib.sha256(config).hexdigest(),
    'readme_sha256': hashlib.sha256(readme).hexdigest(),
    'upstream_safetensors_metadata': info.get('safetensors'),
    'deploy_audit_path': 'outputs/release/pipeline-02/tensor-audit.json',
    'existing_deploy_parameters': prior['total'],
    'hypothetical_total_parameters': prior['total'] + count,
    'under_6B': prior['total'] + count < 6000000000,
    'sources': [
        {'url': 'https://arxiv.org/abs/2402.05672',
         'authors': ['Liang Wang', 'Nan Yang', 'Xiaolong Huang', 'Linjun Yang', 'Rangan Majumder', 'Furu Wei'],
         'year': 2024,
         'quote': 'Three embedding models of different sizes (small / base / large) are provided',
         'scope': 'General multilingual embedding methodology; not Vietnamese tool-agent or noisy-ASR evidence.'},
        {'url': f'https://huggingface.co/{model}/blob/{revision}/README.md',
         'authors': 'intfloat / Liang Wang', 'year': 2024,
         'quote': 'Each input text should start with "query: " or "passage: ", even for non-English texts.',
         'verified_properties': ['12layers', '384dimension', 'mean pooling and L2 normalization', '512token truncation', 'MIT license'],
         'scope': 'No end-to-end agent benefit or latency guarantee. Future experiment frozen separately.'}
    ],
    'model_loaded': False, 'latency_measured': False, 'quality_measured': False,
    'decision': 'Parameter feasibility only; no deployment or qualification; actual package audit required if selected.'
}
assert report['license'] == 'mit' and b'query: ' in readme and b'passage: ' in readme
out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({k: report[k] for k in ['model', 'revision', 'parameters', 'tensors', 'hypothetical_total_parameters', 'under_6B', 'downloaded_model_weight_bytes']}))
print('existing_audit_keys', list(prior))
