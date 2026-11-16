import copy,json,sys,subprocess
from pathlib import Path
sys.path.insert(0,'scripts')
import c_synth_intake as c
from c_generate_synth import safe_noise
from scan_quantity_uncertainty import changes
review=json.loads((c.BASE/'C/c13-quantity-uncertainty-review.json').read_text())
handoff=c.BASE/'C2A.json';d=json.loads(handoff.read_text());exclude=d['synth_quality_exclusions'];exclude['row_ids']=sorted(set(exclude['row_ids'])|set(review['new_exclusion_ids']));exclude['time']=c.now()
d.setdefault('notes',[]).append({'id':'C13-indefinite-quantity-noise-repair','time':c.now(),'note':f"Exclude {len(review['new_exclusion_ids'])} additional noisy views where the indefinite quantity phrase is lost; total future-preparation exclusions {len(exclude['row_ids'])}. Original checksummed deliveries and clean parents remain intact. C34 is being repaired and re-audited before delivery. Existing running snapshots stay frozen.",'evidence':'outputs/handoff/v22/C/c13-quantity-uncertainty-review.json','leak_check':'pass'})
d['updated']=c.now();c.save(handoff,d)
stage=c.SYNTH/'staged/c34';audit=json.loads((stage/'audit.json').read_text())
notes=[
'FAIL: Clean quantity is unspecified; noisy text turns one unspecified group into one pen and removes the quantity cue. Regenerate noisy view before delivery.',
'English literal and Vietnamese destination are exact; optional source omitted and state unchanged.',
'Two named habits resolve from one list; both log on May30, without a repeated read.',
'Vietnamese-to-Korean source and target plus the exact quoted sentence survive the noisy view; one translation.',
'Exact eight-notebook sentence translates to English; source language legitimately omitted.',
'History asks the missing top-up amount; final129000 resolves it directly and balance increases correctly.',
'Historical symbol is known; current correction chooses20 rather than21 market-buy shares without a repeated quote.',
'Explicit29March2026 is normalized correctly and the named habit is logged once; noisy view keeps slots.',
'Both route lookup and48000 top-up are explicitly requested and executed in order.',
'Two distinct requested top-up operations87000 and88000 produce two records and total175000 credit.',
'Route endpoints and93000 top-up survive noise and both requested calls execute.',
'Latest correction replaces earlier translation text; exact new literal is translated once.',
'Observed named product receives quantity5; clean/noisy intent and1160000 cart value agree.',
'Sell side and symbol come from history; answer40 fills only the previously missing quantity.',
'65000 quote fails the inclusive66000 minimum; only a read occurs and state stays unchanged.',
'Explicit no-read/no-change instruction cancels the narrated shopping plan; empty label is correct.',
'Explicit Vietnamese source and Chinese destination preserve the exact eight-notebook literal.',
'Saturday15August context makes Sunday this week16August;1h45 afternoon maps13:45 and one checkout.',
'Historical recipe identity is unambiguous; save directly without an unnecessary repeated search.',
'Requested ingredients are returned by search; observed exact recipe is then saved.'
]
assert len(audit['rows'])==len(notes)
for i,(row,note) in enumerate(zip(audit['rows'],notes,strict=True)):
 row.update(fully_right=i!=0,notes=note)
audit.update(status='REVIEWED_REPAIR_REQUIRED',time=c.now(),score='19/20')
c.save(stage/'audit.json',audit)
archive=c.SYNTH/'staged_archive/c34-r01-quantity-noise';assert not archive.exists();stage.rename(archive)
rows=c.load_rows(Path('work/c-synth/c34-combined.jsonl'));conf=json.loads((c.PACK/'asr_confusions.json').read_text());repaired=[]
for row in rows:
 if not changes(row):continue
 assert all(x['turn']==0 for x in changes(row))
 old=copy.deepcopy(row);row.pop('audio_text_asr',None);row['meta'].pop('noise',None)
 changed=safe_noise(row,conf,row['meta']['seed'])
 assert not changes(row)
 for key in ('audio_text','context','environment','history','label','state_hash_final'):assert row[key]==old[key],(row['id'],key)
 repaired.append({'id':row['id'],'noisy_retained':changed})
out=Path('work/c-synth/c34-combined-r02.jsonl');assert not out.exists();c.write_rows(out,rows)
assert not any(changes(r) for r in rows)
report={'time':c.now(),'source':'C','sources':len(rows),'repaired_noisy_views':len(repaired),'noisy_sources':sum('audio_text_asr' in r for r in rows),'clean_goals_and_labels_unchanged':True,'previous_audit':'19/20','original_sha256':c.sha(Path('work/c-synth/c34-combined.jsonl')),'repaired_sha256':c.sha(out),'repairs':repaired,'tests':37,'ruff':'PASS'}
c.save(c.BASE/'C/c13-c34-quantity-repair.json',report)
p=c.BASE/'C/c13-c34-plan.json';d=json.loads(p.read_text());d.update(status='REPAIRED_RESTAGING',input=str(out),input_sha256=c.sha(out),quantity_repair='c13-c34-quantity-repair.json',time=c.now());c.save(p,d)
c.log(f'C34 initial audit19/20; repairing{len(repaired)} noisy views with clean goals/labels unchanged. Added{len(review["new_exclusion_ids"])} earlier noisy exclusions before future A preparation; originals immutable.')
subprocess.run([sys.executable,'scripts/c_synth_intake.py','stage','--batch','c34','--input',str(out),'--sha256',c.sha(out),'--jobs','2'],check=True)
print(json.dumps({k:v for k,v in report.items() if k!='repairs'}))
