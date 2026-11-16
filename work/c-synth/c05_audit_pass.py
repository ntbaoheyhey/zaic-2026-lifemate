import json,sys
sys.path.insert(0,'scripts')
import c_synth_intake as c
p=c.SYNTH/'staged/c05/audit.json';a=json.loads(p.read_text())
notes=[
'Explicit deferral of stock actions. Empty calls leave holdings, orders and alerts unchanged.',
'Two distinct plays, four tickets each. Separate searches resolve each id; two bookings cost 2280000 and 2240000 and reduce availability by four each.',
'The reserved session id and lot name are already visible in history. One end_session changes its status to ended; no duplicate read.',
'Nine available parking spaces satisfy the stated condition. Reserve four hours on 28 June from 14:00 to 18:00. Noisy view preserves condition, date, duration and intent.',
'User explicitly acknowledges understanding without requesting shopping action. Empty calls correctly preserve cart and orders.',
'The trip has zero seats, below the requested three. Search alone is correct. Both wording views retain the conditional and leave booking state unchanged.',
'Two named pantry products, three packs each, require a single inventory read then two consumes. Stocks fall 17 to 14 and 22 to 19. Noisy introductory words do not change the two explicit requests.',
'Day after tomorrow from 11 July is 13 July. Find then reserve the named lot for one hour starting at 11:00; end time is noon.',
'User explicitly requests inventory then consumes four packs of the named cereal. Stock changes from 14 to 10; no other item changes.',
'Thirty-six available tickets satisfy the requested two. Search followed by booking two is correct, total 1340000.',
'Recipe search returns two servings and ingredients; the at-least-two condition holds. Saving the identified recipe changes only the saved list; no scaling was requested.',
'The request adds six named bottles to the cart and explicitly defers checkout. Search and add produce total 168000. Noise preserves quantity and the no-checkout clause.',
'Explicit route lookup plus creation of a note. Both views preserve the stops and exact quoted note title/content; no unnecessary topup.',
'Search the named chestnut product and add four boxes. Both views retain identity, quantity and cart intent; total 240000.',
'Seven days after 8 October is 15 October. Search the invented train route and book four seats; both views preserve transport, cities, date and quantity.',
'Search the named rice and add one box only. Both views retain the only-cart limitation, so checkout is not called.',
'An explicit market sale of ten shares with a known symbol needs one place_order call. It creates the market sell order; the runtime does not execute holdings at placement.',
'Find the named lot then reserve one hour on 4 May from 17:00 to 18:00. The noisy view retains all slots and both requested actions.',
'Two named shopping products, one of each, are added after separate searches. Cart total is 444000; no checkout because the user explicitly defers it.',
'Four days after 6 July is 10 July. Zero available bus seats fail the at-least-two condition; search only and unchanged bookings are correct in both views.'
]
assert len(notes)==len(a['rows'])==20
for row,note in zip(a['rows'],notes):row.update(fully_right=True,notes=note)
a.update(status='REVIEWED_PASS',reviewed_at=c.now(),review_scope='All selected clean and noisy requests, histories, calls and replayed effects read manually; 20/20 fully right')
c.save(p,a)
print('c05 corrected audit 20/20')
