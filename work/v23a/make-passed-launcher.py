from pathlib import Path
s = Path('work/v23a/launch-pilot.py').read_text()
def replace(old, new):
 global s
 assert old in s, old
 s = s.replace(old, new)
replace('v234-pilot-inputs.json', 'v23A-passed-pilot-inputs.json')
replace("record=manifest['arms'][a.arm]", """record=manifest['arms'][a.arm]
assert record['pilot_verdict']=='pass'
decision=load(bus/'v234-pilot-verdicts.json')['decisions'][record['pilot_variant']]
assert decision['status']=='COMPLETE' and decision['value']=='pass' and decision['job']==record['pilot_resume_job']""")
replace("assert plan['pilot']['variant']==a.arm and plan['pilot']['max_sources']==120 and plan['config']['watchdog_seconds']==50", """assert 'pilot' not in plan and plan['config']['arm_name']==a.arm and plan['config']['watchdog_seconds']==50
assert plan['pilot_continuation']['parent_job']==record['pilot_resume_job']
assert plan['pilot_continuation']['verdict']==decision
assert plan['hard_wall_seconds']+plan['pilot_continuation']['pilot_elapsed_seconds']<=39600""")
replace("assert a.account==record['account'] and plan['hard_wall_seconds']==(3600 if a.arm=='P-FRESH-CTL' else 5400)", "assert a.account==record['account'] and 0<plan['hard_wall_seconds']<=39600")
start=s.index("cutoff=datetime.datetime.fromisoformat(manifest['pilot_cutoff'])")
end=s.index("assert a.account not in [r['account']",start)
s=s[:start]+"""cutoff=None
if a.account in allocation['B_accounts']:
    assert a.arm=='F4syn'
    released=next(r for r in load(bus/'B2A.json')['released_to_A'] if r['account']==a.account)
    cutoff=datetime.datetime.fromisoformat(released['available_until'])-datetime.timedelta(minutes=15)
    assert now()+datetime.timedelta(seconds=plan['hard_wall_seconds'],minutes=10)<cutoff
else:
    allowed=allocation['F4syn']['candidate_accounts'] if a.arm=='F4syn' else [r['account'] for r in allocation['batch'] if r['arm']==a.arm]
    assert a.account in allowed
"""+s[end:]
replace("assert not plan.get('resume') or plan['resume']['parent_job']=='v22a-f4-fri-seg01'", "assert plan['resume']['parent_job']==record['pilot_resume_job']")
replace("assert a.arm!='P-F4syn' or plan['config']['synth_batch_snapshot']==load(bus/'datasets.json')['synth_batches'], 'Freeze accepted SYNTH batches at pilot launch'", """parent_plan=load(Path('kaggle/jobs')/record['pilot_resume_job']/'plan.local.json')
assert plan['config'].get('synth_batch_snapshot')==parent_plan['config'].get('synth_batch_snapshot')
assert plan['config']['pool_pins']==parent_plan['config']['pool_pins']
assert plan['config']['arm']==parent_plan['config']['arm']
assert plan['config']['planned_updates']==parent_plan['config']['planned_updates']""")
replace("parent['session'] in {'V22A','V23A'} and parent['job']=='v22a-f4-fri-seg01'", "parent['session'] in {'V22A','V23A'} and parent['job']==record['pilot_resume_job']")
replace("assert now()+datetime.timedelta(seconds=plan['hard_wall_seconds'],minutes=10)<cutoff\nassert load(bus/'B2A.json')", """if cutoff:
    assert now()+datetime.timedelta(seconds=plan['hard_wall_seconds'],minutes=10)<cutoff
if a.arm!='F4syn':
    assert now()>=datetime.datetime.fromisoformat(load(bus/'v23A-A2-plan.json')['launch_not_before'])
assert load(bus/'B2A.json')""")
replace(";120-source pilot;1.5h;registered matched-control gates;exact optimizer/cosine;claim before push.", ";passing pilot exact continuation;pilot plus continuation<=11h;frozen pools;claim before push.")
replace("remaining>=pre['estimate_hours']+0.7", "remaining>=max(12 if a.arm=='F4syn' else 0,pre['estimate_hours']+0.7)")
replace("'note':'v23.4 PILOT120 '", "'note':'v23 PASSED PILOT CONTINUATION '")
replace('collect matched H20/A152/SYNTH_HOLD;long continuation only afterpass.', 'preserve exact state and public checkpoints;retain frozen training pools.')
compile(s,'launch-passed-pilot.py','exec')
Path('work/v23a/launch-passed-pilot.py').write_text(s)
g=Path('work/v23a/grant-pilot-inputs.py').read_text().replace('v234-pilot-inputs.json','v23A-passed-pilot-inputs.json')
g=g.replace("transport=transfer_for(parent['job']);assert transport\n resources.append(('pilot-parent-'+arm,'datasets',parent['account'],transport['dataset_ref']))", """transport=transfer_for(parent['job'])
 if transport:
  resources.append(('pilot-parent-'+arm,'datasets',parent['account'],transport['dataset_ref']))
 else:
  assert parent['last_remote_status']=='COMPLETE'
  resources.append(('pilot-parent-'+arm,'kernels',parent['account'],parent['kernel_slug']))""")
compile(g,'grant-passed-pilot-inputs.py','exec')
Path('work/v23a/grant-passed-pilot-inputs.py').write_text(g)
print('Generated exact passing-pilot continuation operations; no GPU launches')
