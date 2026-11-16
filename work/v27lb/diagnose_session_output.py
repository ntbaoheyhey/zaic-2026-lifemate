"""Inspect full output names without storing signed URLs or downloading bodies."""
import json

from collect_export import HERE, ROOT, authenticate, claim_for, now
from output_metadata import content_length, session_files

job = 'v27lb-g1d-c1440-merge-01'
out = HERE / 'exports' / job / 'session-listing-diagnostic.json'
assert not out.exists()
claim = claim_for(job)
api = authenticate(ROOT, claim['account'])
files = session_files(api, claim['kernel_slug'] + '/1')
selected = ['merge-result.json', 'release/release.json', 'release/package/models/llm/merge-receipt.json']
lengths = {name: content_length(files[name]) for name in selected}
row = {'time': now().isoformat(), 'job': job, 'full_paths': sorted(files), 'metadata_lengths': lengths,
       'signed_urls_stored': False, 'downloaded_bodies': False}
out.write_text(json.dumps(row, indent=2) + '\n')
print(json.dumps({'files': len(files), 'metadata_lengths': lengths, 'downloaded_bodies': False}))
