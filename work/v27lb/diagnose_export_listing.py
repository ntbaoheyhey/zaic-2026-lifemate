"""Save bounded listing pages only; never download export files."""
import json

from collect_export import HERE, ROOT, authenticate, claim_for, now

job = 'v27lb-g1d-c1440-merge-01'
out = HERE / 'exports' / job / 'listing-diagnostic.json'
assert not out.exists()
claim = claim_for(job)
api = authenticate(ROOT, claim['account'])
pages, token, seen = [], None, set()
for index in range(10):
    page = api.kernels_list_files(claim['kernel_slug'] + '/1', page_token=token, page_size=100)
    rows = [{'name': item.name, 'size': item.size} for item in page.files]
    pages.append({'index': index, 'requested_token': token, 'next_token': page.next_page_token, 'files': rows})
    token = page.next_page_token
    if not token or token in seen:
        break
    seen.add(token)
out.write_text(json.dumps({'time': now().isoformat(), 'job': job, 'pages': pages}, indent=2) + '\n')
names = {}
duplicates = []
for page in pages:
    for row in page['files']:
        if row['name'] in names:
            duplicates.append({'name': row['name'], 'prior_size': names[row['name']], 'size': row['size']})
        names[row['name']] = row['size']
print(json.dumps({'pages': len(pages), 'counts': [len(p['files']) for p in pages],
                  'unique_files': len(names), 'duplicates': duplicates[:12], 'next_token': token}))
