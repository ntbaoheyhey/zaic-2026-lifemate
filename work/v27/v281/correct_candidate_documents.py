"""Preserve historical handoff bytes and prominently apply the v28.1 correction."""
import json
import sys
from common import ROOT, HERE, sha, load, write, now

PATHS = ['outputs/release/v27-g1d-c720/SUBMIT.md',
         'outputs/release/v27-g1d-c720/final-build-v279/SUBMIT.md',
         'research/lifemate/v28-final-summary.md']
HEADER = ("# v28.1 — pre-built candidate, selection at18:00\n\n"
          "The c720 archive is a pre-built candidate. Model selection is scheduled for16November2026at18:00VN.\n"
          "Optional advance Drive upload is allowed. Wait for the selected final archive before portal submission or today's sole Docker test.\n"
          "The report below was generated before the14:05 v28.1 correction. Its early-final wording is historical and superseded by this notice.\n"
          "Archive/image/source bytes and all technical measurements are unchanged.\n\n---\n\n")
folder = HERE / 'candidate-document-history'
checker = '--checker' in sys.argv
if not checker:
    assert now().hour < 18 and not folder.exists()
    folder.mkdir()
    rows = []
    for index, name in enumerate(PATHS):
        path = ROOT / name; original = path.read_bytes()
        copy = folder / (str(index) + '.md'); copy.write_bytes(original)
        pin = sha(copy)
        path.write_bytes(HEADER.encode() + original)
        rows.append({'file': name, 'original': str(copy.relative_to(ROOT)),
                     'original_sha256': pin, 'corrected_sha256': sha(path)})
    write(folder / 'receipt.json', {'time': now().isoformat(), 'status': 'AWAIT_CHECKER', 'rows': rows})
else:
    receipt = load(folder / 'receipt.json')
    assert [row['file'] for row in receipt['rows']] == PATHS
    for row in receipt['rows']:
        original, corrected = ROOT / row['original'], ROOT / row['file']
        assert sha(original) == row['original_sha256'] and sha(corrected) == row['corrected_sha256']
        assert corrected.read_bytes() == HEADER.encode() + original.read_bytes()
    write(ROOT / 'outputs/handoff/v22/C/v27C-v281-candidate-documents.json', {
        'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True,
        'rows': receipt['rows'], 'archive_image_source_mutations': 0, 'candidate_not_final': True,
        'old_document_bytes_preserved': True})
print(json.dumps({'verdict': 'GO' if checker else 'AWAIT_CHECKER', 'documents': 3, 'candidate_not_final': True}))
