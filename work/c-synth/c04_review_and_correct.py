import json,sys,copy,hashlib
from pathlib import Path
sys.path.insert(0,'scripts')
import c_synth_intake as c
from synthlib import write_rows
stage=c.SYNTH/'staged/c04'
audit=json.loads((stage/'audit.json').read_text())
notes=[
'Two separate reservations are explicit: same lot/date/start, five then six hours. One lookup supplies the id; free spots fall from 50 to 48. Noisy wording is garbled but keeps the extra booking and both durations.',
'Lookup identifies the named event; four tickets decrease availability 33 to 29. The noisy view preserves event identity and quantity.',
'Two distinct grocery products, three boxes each, require two searches and two additions. Both spoken and digit quantities agree; noisy words keep both product slots.',
'Six days after 17 August is 23 August. Twenty available bus seats satisfy the at-least-one condition; one seat is booked.',
'Historical order_status identifies the delivered pen order. Broken goods maps to damaged; one request_return suffices and the order becomes return_requested. Noisy view retains return intent and the damage reason.',
'Find the named lot, then reserve at noon on 27 July for three hours. End time 15:00 and one consumed spot agree.',
'Checkout of the current cart explicitly specifies address and cash on delivery. One call places the existing three-item cart and clears it.',
'Forty-one tickets satisfy the one-ticket condition; one booking leaves forty. No missing slot or extra write.',
'The requested grocery item is in stock. Four boxes are added after search, without checkout. Noise preserves condition polarity, item and quantity.',
'User requests only current holdings. One portfolio read returns the stored position and leaves state unchanged.',
'Recipe search returns the requested ingredients and id; save then stores that recipe only. A get call is unnecessary because no full steps were requested.',
'Seven days after 24 March is 31 March. Train, origin, destination and five seats match both wording views; search and booking reduce availability by five.',
'Known delivered order id comes from history. Broken goods maps to damaged, with one return request; noisy filler changes do not change the request.',
'List identifies the named breathing habit; logging 19 July matches the explicit date. The resulting log and reset streak follow the fixture runtime.',
'FAIL: noisy insertion changes sending a car to sending a group of cars. The single-reservation label no longer unambiguously covers the noisy request; retain the clean request only in a corrected, revalidated batch.',
'Day after tomorrow from 22 March is 24 March. The three-seat bus booking keeps cities, date and quantity in the noisy view despite a corrupted seat noun.',
'Only status of existing ecommerce orders is requested. One read returns both orders and changes no state.',
'Quote is explicitly requested before a market sell of ten shares. One quote read and one sell order match; placing an order does not execute holdings in this runtime.',
'The named event has 32 tickets, satisfying at least four. Four are booked; noisy wording preserves quantity and condition.',
'Unknown delivered order requires status lookup before its damaged-goods return. The subsequent note uses exactly the quoted title and content in both views.'
]
assert len(audit['rows'])==len(notes)==20
for row,note in zip(audit['rows'],notes):
 row['fully_right']=not note.startswith('FAIL:');row['notes']=note
audit['status']='REVIEWED_SUPERSEDED_BY_NOISE_CORRECTION';audit['reviewed_at']=c.now()
c.save(stage/'audit.json',audit)
raw=c.load_rows('work/c-synth/c04-r02/sources.jsonl'); corrected=[]
for row in raw:
 clean=row['audio_text'].lower().split(); noisy=row.get('audio_text_asr','').lower().split()
 if 'nhóm' in noisy and 'nhóm' not in clean:
  corrected.append(row['id']);row.pop('audio_text_asr');row['meta'].pop('noise',None)
out=Path('work/c-synth/c04-r03');out.mkdir()
write_rows(out/'sources.jsonl',raw)
c.save(out/'correction.json',{'time':c.now(),'reason':'Remove noisy-only group insertion; clean request and solver label unchanged','input_sha256':c.sha('work/c-synth/c04-r02/sources.jsonl'),'sources_sha256':c.sha(out/'sources.jsonl'),'sources':len(raw),'noisy_sources':sum(bool(r.get('audio_text_asr')) for r in raw),'corrected_ids':corrected,'original_audit':'19/20; batch not delivered','parent_generation':'work/c-synth/c04-r02/generation.json'})
archive=c.SYNTH/'staged_archive/c04-r02';archive.parent.mkdir(exist_ok=True);stage.rename(archive)
# Publish a precise advisory for already delivered noisy views, preserving artifacts.
ids=['syn-c-c01-001194:noisy','syn-c-c02-001653:noisy']
report={'time':c.now(),'status':'A_EXCLUSION_REQUESTED','row_ids':ids,'reason':'Train-confusion insertion of group noun makes singular parking request ambiguous; exclude noisy views only, clean parents remain valid','delivered_artifacts_changed':False,'c04_removed_noisy_views':corrected,'evidence':'outputs/handoff/v22/synth/staged_archive/c04-r02/audit.json'}
c.save(c.BASE/'C/c13-noisy-group-exclusions.json',report)
p=c.BASE/'C2A.json';d=json.loads(p.read_text());d['synth_quality_exclusions']=report
note='C13 quality correction: exclude noisy rows syn-c-c01-001194:noisy and syn-c-c02-001653:noisy due to a group-noun insertion changing singular parking semantics. Clean parents and original checksummed artifacts remain valid. Details: C/c13-noisy-group-exclusions.json. C04 is corrected before delivery.'
if isinstance(d.get('notes'),list):d['notes'].append(note)
else:d['notes']=str(d.get('notes',''))+'\n'+note
d['updated']=c.now();c.save(p,d)
c.log('c04 initial audit19/20; three group-insertion noisy views removed before delivery; original staged input/audit archived. C2A requests A to exclude two earlier noisy views without altering their clean parents or immutable deliveries. Corrected c04 will be restaged and randomly audited.')
print('original audit19/20; corrected noisy ids',corrected,'prior noisy exclusion ids',ids)
