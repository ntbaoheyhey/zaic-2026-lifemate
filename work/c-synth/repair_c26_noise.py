import copy
import json
import sys
from pathlib import Path
from collections import Counter
import re

sys.path.insert(0, 'scripts')
import c_synth_intake as c
from c_generate_synth import safe_noise
from synthlib import load_rows, write_rows

stage = c.SYNTH / 'staged/c26'
assert not (stage / 'final.json').exists()
notes = [
    'The product identity is absent; ask only product_id and leave the cart untouched. The noisy request still lacks an identity.',
    'Read ZVNE quote, then create exactly the requested note; the quoted title and body survive the noisy view.',
    'The explicit target is English and the exact five-ticket sentence is translated; no state mutation is required.',
    'Observed hourly price 15000 is above the strict 14000 threshold, so the requested lookup is the only call.',
    'Three days after February 23 is February 26; quarter past four in the afternoon is 16:15, with two hours reserved.',
    'The nonempty grocery cart is checked out to the exact stated address and cleared once.',
    'Recipe search scales ingredients to six servings; the separate calendar request is March 2 from 10:00 to 12:00 at the named location.',
    'The historical list grounds the first pantry item; the correction replaces two packs with one and decrements stock from 16 to 15.',
    'The excluded parking lot is skipped, the cheaper alternative has zero spots, and the available remaining lot is reserved for one hour tomorrow at 14:00.',
    'Resolve each of the two distinct products, adding six units of each without checkout.',
    'Resolve each named product and add five units of each; no order is placed.',
    'The requested route lookup precedes a 119000 top-up, taking the balance from 6000 to 125000.',
    'FAIL: clean selection is correct, but the noisy phrase changes the named exclusion from khong phai to khong thay and makes it ambiguous.',
    'The route/date are specified but the seat count is expressly undecided; ask seats and do not reserve.',
    'Recipe search supplies ingredients scaled from four to five servings; no extra detail lookup or write is needed.',
    'Translate only the new book sentence into English; the earlier chair translation is history and is not repeated.',
    'Only the named event search is requested; the noisy view retains its exact name and no booking is made.',
    'Translate the exact nine-ticket sentence into English without changing state.',
    'Search the named bottle then add six units; the instruction explicitly stops at the cart.',
    'The route lookup is expressly requested before topping up 119000, taking the balance from 49000 to 168000.',
]
audit = json.loads((stage / 'audit.json').read_text())
assert len(audit['rows']) == len(notes) == 20
for i, (row, note) in enumerate(zip(audit['rows'], notes)):
    row.update(fully_right=(i != 12), notes=note)
audit.update(status='REVIEWED_19_OF_20_REPAIR_BEFORE_DELIVERY', time=c.now())
c.save(stage / 'audit.json', audit)

source = Path('work/c-synth/c26-combined.jsonl')
rows = load_rows(source)
confusions = json.loads((c.PACK / 'asr_confusions.json').read_text())
locked = {'phai', 'co'}  # Actual Unicode operator tokens are defined below.
locked = {'phải', 'có', 'và', 'hoặc', 'hay', 'mà', 'khi', 'vẫn', 'mới', 'nào'}
affected, removed = [], []
for row in rows:
    clean = Counter(re.findall(r'\w+', row['audio_text'].casefold()))
    noisy = Counter(re.findall(r'\w+', row.get('audio_text_asr', row['audio_text']).casefold()))
    changed = sorted(word for word in locked if clean[word] != noisy[word])
    if not changed:
        continue
    invariant = copy.deepcopy({k: row[k] for k in ('environment', 'label', 'state_hash_final', 'audio_text', 'history')})
    row.pop('audio_text_asr', None)
    row['meta'].pop('noise', None)
    kept = safe_noise(row, confusions, row['meta']['seed'])
    if not kept:
        removed.append(row['id'])
    assert invariant == {k: row[k] for k in invariant}
    after = Counter(re.findall(r'\w+', row.get('audio_text_asr', row['audio_text']).casefold()))
    assert all(clean[word] == after[word] for word in locked)
    affected.append({'id': row['id'], 'changed_operators': changed, 'noisy_retained': kept})

out = Path('work/c-synth/c26-combined-r02.jsonl')
assert not out.exists()
write_rows(out, rows)
report = {'time': c.now(), 'source_sha256': c.sha(source), 'repaired_sha256': c.sha(out),
          'affected_sources': len(affected), 'noisy_removed': len(removed),
          'noisy_sources_after': sum(bool(r.get('audio_text_asr')) for r in rows),
          'clean_request_environment_history_labels_unchanged': True, 'affected': affected}
c.save(c.BASE / 'C/c13-c26-noise-repair.json', report)
archive = c.SYNTH / 'staged_archive/c26-connective-noise-pre-repair'
assert not archive.exists()
stage.rename(archive)
c.log('c26 initial manual audit19/20; ambiguity in a noisy named exclusion diagnosed. Archived the undelivered stage and repaired operator-changing noisy views only; all clean requests, states, histories and labels retained. Fresh staging and random audit required.')
p = c.BASE / 'C/c13-c26-plan.json'
d = json.loads(p.read_text())
d.update(status='RESTAGING_AFTER_NOISE_REPAIR', input=str(out), input_sha256=c.sha(out), initial_audit='19/20', noise_repair=str((c.BASE/'C/c13-c26-noise-repair.json').relative_to(c.ROOT)))
c.save(p, d)
print(json.dumps({k:v for k,v in report.items() if k != 'affected'}))
