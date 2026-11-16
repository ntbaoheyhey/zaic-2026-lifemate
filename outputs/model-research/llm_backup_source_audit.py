"""CPU/network-only pinned public source and safetensors-header audit."""
import concurrent.futures
import datetime
import hashlib
import json
import math
import pathlib
import struct
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path('outputs/model-research/llm-backup-sources-01')

def get(url):
    with urllib.request.urlopen(urllib.parse.quote(url, safe=':/?=&'), timeout=45) as response:
        return response.read()

def audit(repo):
    directory = ROOT / repo.replace('/', '--')
    directory.mkdir(parents=True, exist_ok=True)
    provenance = directory / 'run.json'
    if provenance.exists():
        record = json.loads(provenance.read_text())
    else:
        info = json.loads(get('https://huggingface.co/api/models/' + repo))
        commits = json.loads(get('https://huggingface.co/api/models/' + repo + '/commits/main'))
        commit = next(c for c in commits if c['date'] < '2026-10-26T00:00:00')
        record = dict(repo=repo, revision=commit['id'], commit_date=commit['date'],
                      created_at=info.get('createdAt'), license=info.get('cardData', {}).get('license'),
                      safetensors_metadata=info.get('safetensors'), files={})
    revision = record['revision']
    info = json.loads(get(f'https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true'))
    record['pinned_safetensors_metadata'] = info.get('safetensors')
    names = {item['rfilename']: item for item in info.get('siblings', [])}
    small = ['config.json', 'tokenizer_config.json', 'chat_template.jinja', 'README.md',
             'LICENSE', 'LICENSE.txt', 'LICENSE.md', 'MiniCPM Model License.md']
    for name in small:
        if name not in names or (directory / name).exists():
            continue
        try:
            data = get(f'https://huggingface.co/{repo}/resolve/{revision}/{name}')
            (directory / name).write_bytes(data)
            record['files'][name] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
        except urllib.error.HTTPError as exc:
            record['files'][name] = dict(error=exc.code)
    total = 0
    tensor_count = 0
    headers = []
    for name, item in names.items():
        if not name.endswith('.safetensors') or '/' in name:
            continue
        url = f'https://huggingface.co/{repo}/resolve/{revision}/{name}'
        request = urllib.request.Request(url, headers={'Range': 'bytes=0-7'})
        with urllib.request.urlopen(request, timeout=45) as response:
            length_bytes = response.read(8)
        size = struct.unpack('<Q', length_bytes)[0]
        if size > 5000000:
            raise ValueError('Header exceeds audit bound')
        request = urllib.request.Request(url + '?header=1', headers={'Range': f'bytes=8-{7+size}'})
        with urllib.request.urlopen(request, timeout=45) as response:
            if response.status == 206:
                if not response.headers.get('Content-Range', '').startswith('bytes 8-'):
                    raise ValueError('Unexpected range response')
                data = response.read(size)
            else:
                response.read(8)
                data = response.read(size)
        if len(data) != size:
            raise ValueError('Incomplete header')
        header = json.loads(data)
        tensors = {k: v for k, v in header.items() if k != '__metadata__'}
        count = sum(math.prod(v['shape']) for v in tensors.values())
        total += count
        tensor_count += len(tensors)
        header_path = directory / (name + '.header.json')
        if not header_path.exists():
            header_path.write_bytes(data)
        headers.append(dict(file=name, parameters=count, tensors=len(tensors),
                            dtypes=sorted({v['dtype'] for v in tensors.values()}),
                            header_sha256=hashlib.sha256(data).hexdigest(),
                            published_weight_sha256=item.get('lfs', {}).get('sha256'),
                            full_weight_hash_verified=False))
    record['header_audit'] = dict(parameters=total if headers else None,
        tensors=tensor_count, shards=headers, method='sum product(shape), all stored elements, no tied or buffer subtraction',
        payload_downloaded=False, inference_run=False)
    record['observed_at'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    provenance.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
    return dict(repo=repo, revision=revision, count=total if headers else None,
                shards=len(headers), license=record['license'])

def safe(repo):
    try:
        return audit(repo)
    except Exception as exc:
        return {'repo': repo, 'error': str(exc)}

if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(safe, sys.argv[1:]):
            print(json.dumps(result, ensure_ascii=False), flush=True)
