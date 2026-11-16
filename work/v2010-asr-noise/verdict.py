import json
from datetime import datetime
from pathlib import Path
root=Path('work/v2010-asr-noise');now=datetime.now().astimezone().isoformat()
audit=json.loads((root/'audit20.json').read_text()); eligibility=json.loads((root/'eligibility.json').read_text())
judgments={
 'train_0562':(False,'Album intent/title substantially corrupted; an unchanged no-call label does not prove semantic preservation.'),
 'train_0688':(False,'Added appointment cue makes immediate versus scheduled action ambiguous.'),
 'train_0755':(False,'Historical newer-period selection changes to a past-period statement; all-turn labels are no longer unambiguous.'),
 'train_0622':(False,'Historical trial/prototype conclusion is corrupted and is needed by the requested note.'),
 'train_1405':(False,'Spoken quantity2300 and cable/metre information disappear despite unchanged digit-only checks.'),
 'train_1195':(True,'TV/tivi orthographic variation; conditional temperature and both device actions retained.'),
 'train_1259':(False,'Historical drink order and spoken thermostat number are corrupted; all-turn supervision would teach unsupported targets.'),
 'train_0783':(False,'Historical course title and opening-date request are materially corrupted.'),
 'train_0616':(True,'Minor pronoun/station recognition noise; named station,destination and reserve-then-route intent retained.'),
 'train_0740':(True,'Cancellation/no-flight intent remains explicit despite connective noise.'),
 'train_0508':(True,'Named subscription cancellation and draft-only email remain inferable; explicit self-send instruction retained.'),
 'train_1579':(True,'QR/wallet renewal intent and named merchant preserved; minor renewal phrase noise.'),
 'train_1155':(False,'Historical named-contact messaging request becomes a library/reminder-like request; historical action target is not supported.'),
 'train_0359':(False,'Historical wallet-balance request loses its wallet referent.'),
 'train_0711':(True,'First-aid podcast search and two-episode ambiguity remain; later queue request unchanged.'),
 'train_0899':(False,'Historical baby-seat requirement disappears,removing a material bike-selection constraint.'),
 'train_0710':(True,'Contact disambiguation retained; spoken email at-sign near-homophone remains recoverable in explicit email context.'),
 'train_0112':(True,'Internet bill payment context,wallet and bank fallback remain explicit despite first-verb noise.'),
 'train_0016':(True,'Weather branch,two-hour postponement and mother SMS retained; football near-homophone can be grounded by event list.'),
 'train_0477':(True,'Vitamin reminder time and walking duration retained; additive request remains inferable.')}
assert set(judgments)==set(eligibility['audit_ids'])=={r['id'] for r in audit}
review=[{'id':r['id'],'accepted':judgments[r['id']][0],'reason':judgments[r['id']][1]} for r in audit]
report={'time':now,'status':'FAIL_MANUAL_SEMANTIC_PRESERVATION','manual_pass':sum(r['accepted'] for r in review),'manual_total':20,'required_pass':18,'screen_eligible':eligibility['eligible_sources'],'fixed_selected_sources':64,'all_candidate_rows_quarantined':True,'accepted_training_rows':0,'new_gpu_hours':0,'reviews':review,'limitation':'Textual screening misses spoken-number loss and corrupted historical references;current-action-only labels would not repair all-turn targets. No weaker filter or replacement audit is authorized by this result.'}
assert report['manual_pass']==10
(root/'audit-verdict.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
with Path('research/lifemate/V20-FINDINGS.jsonl').open('a') as f:f.write(json.dumps({'id':'v2010-i21-semantic-fail','time':now,'claim':'I21 retained-ASR2 CPU screen yields127of294sources with exact digits/scope/literal checks,but fixed64source audit passes10of20<18. Spoken numbers and historical references can disappear without changing digits or literal tool arguments. Quarantine all127;0training rows and0GPU,no replacement audit or scale.','status':'confirmed','evidence':'work/v2010-asr-noise/audit-verdict.json'})+'\n')
with Path('outputs/handoff/v20/RESULTS.jsonl').open('a') as f:f.write(json.dumps({'time':now,'run_id':'v20-i21-asr-noise-cpu-01','status':'FAIL_MANUAL_SEMANTIC_PRESERVATION','screened':294,'screen_eligible':127,'manual_pass':10,'manual_total':20,'accepted_training_rows':0,'gpu_hours_actual':0,'evidence':'work/v2010-asr-noise/audit-verdict.json'})+'\n')
p=Path('outputs/handoff/v20/BOARD.md');s=p.read_text();s=s.replace('CPU eligibility registered;no GPU or quality claim |','FAIL manual10/20<18;127screened candidates all quarantined;0training rows/0GPU;no scale |');s+='\nDECIDED v20.10: close I21 after fixed semantic audit10/20;numeric-digit and literal filters miss spoken-number loss and corrupted historical user requests. All-turn targets cannot safely be retained. Preserve all artifacts;no GPU,filter relaxation or replacement audit. Evidence:work/v2010-asr-noise/audit-verdict.json.\n';p.write_text(s)
with Path('outputs/handoff/v20/RESEARCH-V20.md').open('a') as f:f.write('\nI21 CPU result:127of294sources passed the preregistered mechanical screen;the fixed64source pool scored10/20 on its hash-selected semantic audit. Spoken numbers and historical references were materially corrupted. All127candidates remain quarantined. → Changes: close this unmodified cached-noise recipe;no GPU or further data audit. A new idea must address the identified supervision defect explicitly.\n')
p=Path('research/lifemate/V20-NOW.md');lines=p.read_text().splitlines();lines[3]='Running S3seg02(acc15),I18seg01(acc16),I20attempt02(acc17);live06:51VN,next07:06VN.';lines[5]='Next: inspect existing S3 full-epoch handoff and remaining budget;collect due jobs07:06VN.';lines[10]='On track with v20.9 calendar:10:00F1 verdict done;20:00G1 pending;G3 forecast over cap;self-check06:52VN.';lines[-1]='Updated '+now+';I21 semantic audit10/20 FAIL,0GPU;S3/I18/I20 active.';p.write_text('\n'.join(lines)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='reviews'}))
