import collections,copy,difflib,json,re,sys
from pathlib import Path
sys.path.insert(0,'scripts')
import c_generate_synth as g
import c_synth_intake as c
from synthlib import write_rows
stage=c.SYNTH/'staged/c05'
audit=json.loads((stage/'audit.json').read_text())
notes=[
'Search identifies the named play and its 62 available tickets. Booking two matches the request, with total 760000 and 60 remaining.',
'List explicitly requested before logging the reading habit. Today is 25 January; log date and runtime streak reset match.',
'One available parking space satisfies the condition. A two-hour booking on 8 April starts at 17:00 and ends at 19:00.',
'Historical search already gives the soup recipe id. Only saving is requested now; one save suffices and changes the saved list.',
'The prior route read is already completed. Current request adds 79000 to the card, giving 112000; no repeated route read is needed.',
'Explicit route lookup and separate topup match both views. Origin, destination and 29000 are preserved; balance becomes 61000.',
'The named play is found then two tickets are booked. Noise keeps the event name, quantity and booking intent; total 640000.',
'The explicit target language is English and French is excluded. The exact quoted cup sentence is translated once, with no state change.',
'Three days after 30 March is 2 April. Checkout uses the existing cart, the specified address and 13:00 delivery; it does not add items.',
'Route lookup is explicitly requested before a fixed 113000 topup. Both calls are needed; balance changes from 38000 to 151000.',
'FAIL: the noisy view substitutes vao with khoi before the reservation time, making direction/time ambiguous. The clean request and label are correct; regenerate noise before delivery.',
'No seats are available, so the requested at-least-five condition fails. Search alone is correct; no booking or mutation occurs. Noisy view preserves this condition.',
'Three days after 15 March is 18 March; reserve one hour starting at 14:00, ending at 15:00. Noisy filler changes preserve all slots.',
'Historical inventory gives the specific pantry id. Consume two packs, reducing 17 to 15; no extra read. Both views retain the unit and quantity.',
'Day after tomorrow from 1 February is 3 February. Explicit lookup precedes a four-hour booking from 17:00 to 21:00.',
'Four days after 16 February is 20 February. Find the named lot then reserve four hours from 10:00 to 14:00.',
'User explicitly says there is no task to perform. No calls and unchanged state are correct.',
'The user revises an unexecuted tentative quantity of three to two. Known bus trip id comes from history; book two seats on 22 August without repeating search.',
'English is explicit and French excluded in both views. The quoted open-window text survives exactly; one translate call and no mutation.',
'Requested inventory lookup identifies the named sunflower seeds. Consuming four packs reduces stock from seven to three.'
]
assert len(notes)==len(audit['rows'])==20
for row,note in zip(audit['rows'],notes):row.update(fully_right=not note.startswith('FAIL:'),notes=note)
audit.update(status='REVIEWED_SUPERSEDED_BY_NOISE_CORRECTION',reviewed_at=c.now())
c.save(stage/'audit.json',audit)
# Compare only locally invented previously delivered rows. Never modify their bytes.
critical=set('khỏi chả chớ hông hong chừa thôi bỏ bớt đóng ngừng trống đầy đúng thỏa trở lên xuống bắt đầu kết thúc đăng ký thanh toán'.split())
allowed={('khỏi','khởi'),('đúng','trúng')}
flagged=[]
for p in sorted((c.SYNTH/'accepted').glob('c*-sources.jsonl')):
 batch=p.name.split('-')[0]
 train_ids={r['id'] for r in c.load_rows(c.SYNTH/'accepted'/f'synth-{batch}-accepted.jsonl') if r.get('view')=='noisy'}
 for row in c.load_rows(p):
  if row['id']+':noisy' not in train_ids:continue
  clean=re.findall(r'\w+',row['audio_text'].casefold());noisy=re.findall(r'\w+',row.get('audio_text_asr','').casefold())
  edits=[]
  for op,i,j,k,l in difflib.SequenceMatcher(None,clean,noisy,autojunk=False).get_opcodes():
   pair=(' '.join(clean[i:j]),' '.join(noisy[k:l]))
   if op!='equal' and (set(clean[i:j])|set(noisy[k:l]))&critical and pair not in allowed:edits.append(pair)
  if edits:flagged.append({'id':row['id']+':noisy','batch':batch,'edits':edits,'reason':'Potential action, polarity or condition ambiguity; conservatively exclude noisy view only'})
report={'time':c.now(),'status':'A_EXCLUSION_REQUESTED','scope':'C01-C04 noisy training views only; no clean or hold rows excluded','rows':len(flagged),'per_batch':dict(collections.Counter(r['batch'] for r in flagged)),'rows_reviewed':flagged,'delivered_artifacts_changed':False,'evidence':'outputs/handoff/v22/synth/staged_archive/c05-r02/audit.json'}
c.save(c.BASE/'C/c13-noisy-semantic-exclusions.json',report)
p=c.BASE/'C2A.json'; payload=json.loads(p.read_text()); old=payload.get('synth_quality_exclusions',{})
ids=sorted(set(old.get('row_ids',[]))|{r['id'] for r in flagged})
payload['synth_quality_exclusions']={'time':c.now(),'status':'A_EXCLUSION_REQUESTED','row_ids':ids,'reason':'Conservative quarantine of noisy views with potential action, polarity, quantity or condition ambiguity; clean parents remain valid','delivered_artifacts_changed':False,'evidence':['outputs/handoff/v22/C/c13-noisy-group-exclusions.json','outputs/handoff/v22/C/c13-noisy-semantic-exclusions.json']}
payload.setdefault('notes',[]).append({'id':'C13-noisy-semantics-c05-review','time':c.now(),'leak_check':'pass','note':f'Apply synth_quality_exclusions to training preparation: {len(ids)} noisy views across C01-C04 are excluded conservatively, including prior quantity flags. Clean parents and immutable accepted artifacts remain valid. The scan flags ambiguity, not a measured error rate. C05 noisy views are regenerated with direction/polarity/condition/action tokens locked.'})
payload['updated']=c.now();c.save(p,payload)
c.log(f'c05 initial audit19/20; direction ambiguity found in one noisy view. A exclusion list now contains {len(ids)} noisy rows including earlier group flags; all clean parents and delivered file hashes unchanged. C05 noise regeneration starts.')
source=Path('work/c-synth/c05-r02/sources.jsonl'); rows=c.load_rows(source);confusions=json.loads((c.PACK/'asr_confusions.json').read_text())
old_noisy={r['id'] for r in rows if r.get('audio_text_asr')}; generated=0
for row in rows:
 if row['id'] not in old_noisy:continue
 label=copy.deepcopy(row['label']);clean=row['audio_text'];state=row['state_hash_final']
 row.pop('audio_text_asr',None);row['meta'].pop('noise',None)
 generated+=g.safe_noise(row,confusions,row['meta']['seed'])
 assert row['label']==label and row['audio_text']==clean and row['state_hash_final']==state
out=Path('work/c-synth/c05-r03');out.mkdir(exist_ok=False);write_rows(out/'sources.jsonl',rows)
c.save(out/'correction.json',{'time':c.now(),'reason':'Regenerate only noisy views with direction/polarity/condition/action tokens locked; clean requests, environments and solver labels unchanged','input_sha256':c.sha(source),'sources_sha256':c.sha(out/'sources.jsonl'),'sources':len(rows),'noisy_sources':generated,'original_noisy_sources':len(old_noisy),'original_audit':'19/20; batch not delivered','parent_generation':'work/c-synth/c05-r02/generation.json','generator_sha256':c.sha(Path(g.__file__))})
archive=c.SYNTH/'staged_archive/c05-r02';stage.rename(archive)
print(json.dumps({'prior_noisy_exclusions':len(ids),'new_flags_per_batch':report['per_batch'],'sources':len(rows),'noisy':generated,'sha256':c.sha(out/'sources.jsonl')}))
