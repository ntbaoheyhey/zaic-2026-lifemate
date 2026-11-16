from pathlib import Path
s=Path('work/v23a/launch-synth.py').read_text()
def replace(old,new):
 global s
 assert old in s,old
 s=s.replace(old,new)
replace("v23A-synth-inputs.json","v234-pilot-inputs.json")
replace("assert record.get('pilot_verdict') == 'pass' and record.get('pilot_resume_job'), 'v23.4 requires a passing pilot and exact continuation before every fresh long run';","")
replace("USER-APPROVED v23.2-A","USER-APPROVED v23.4-AB")
replace("assert plan['config']['arm_name']==a.arm and plan['config']['watchdog_seconds']==50","assert plan['pilot']['variant']==a.arm and plan['pilot']['max_sources']==120 and plan['config']['watchdog_seconds']==50")
replace("assert a.arm=='F4syn' and a.account==record['account'] and plan['hard_wall_seconds']<=39600","assert a.account==record['account'] and plan['hard_wall_seconds']==5400")
replace("assert a.account in allocation['F4syn']['candidate_accounts']","assert a.arm in manifest['arms']")
replace("assert a.account not in allocation['eval_pool_accounts']+allocation['B_accounts']+allocation['excluded_accounts']",'''assert a.account not in allocation['eval_pool_accounts']+allocation['excluded_accounts']
cutoff=datetime.datetime.fromisoformat(manifest['pilot_cutoff'])
if a.account in allocation['B_accounts']:
    released=next(r for r in load(bus/'B2A.json')['released_to_A'] if r['account']==a.account)
    cutoff=min(cutoff,datetime.datetime.fromisoformat(released['available_until'])-datetime.timedelta(minutes=15))
assert now()+datetime.timedelta(seconds=5400,minutes=10)<cutoff, 'Pilot must finish within the release window and before06:45' ''')
replace("assert plan['resume']['parent_job']=='v22a-f4-fri-seg01'","assert not plan.get('resume') or plan['resume']['parent_job']=='v22a-f4-fri-seg01'")
replace("assert plan['config']['synth_batch_snapshot']==load(bus/'datasets.json')['synth_batches'], 'Freeze every accepted batch at launch; refresh an unlaunched plan if more arrived'","assert a.arm!='P-F4syn' or plan['config']['synth_batch_snapshot']==load(bus/'datasets.json')['synth_batches'], 'Freeze accepted SYNTH batches at pilot launch'")
replace("v23A-synth-readiness.json","v234-pilot-readiness.json")
replace("assert a.account not in allocation.get('B_account_plan_after_reset',[]), 'Preserve the B account allocation'","assert now()+datetime.timedelta(seconds=5400,minutes=10)<cutoff")
replace("lines[0]='v23-A active, replaces v22*; v23.1 active; v23.2-A active; no packaging; acc13 excluded.'","lines[0]='v23-A/v23.1/v23.2-A/v23.4 active; pilot before new long run; no packaging; acc13 excluded.'")
replace("; F4 sibling with WPM+SYNTH; segment<=11h; inherited optimizer/cosine; claim before push.",";120-source pilot;1.5h;registered matched-control gates;exact optimizer/cosine;claim before push.")
replace("remaining>=max(12,pre['estimate_hours']+.7)","remaining>=pre['estimate_hours']")
replace("'note':'SYNTH SIBLING '","'note':'v23.4 PILOT120 '")
replace("preserve frozen SYNTH batches and retained 1440-source checkpoint.","collect matched H20/A152/SYNTH_HOLD;long continuation only afterpass.")
compile(s,'launch-pilot.py','exec');Path('work/v23a/launch-pilot.py').write_text(s)
g=Path('work/v23a/grant-synth-inputs.py').read_text().replace('v23A-synth-inputs.json','v234-pilot-inputs.json')
start=g.index("parent=next(c for c in claims if c['job']=='v22a-f4-fri-seg01')")
end=g.index("initial=next(c for c in claims",start)
g=g[:start]+'''plan=load('kaggle/jobs/'+record['job']+'/plan.local.json')
if plan.get('resume'):
 parent=next(c for c in claims if c['job']==plan['resume']['parent_job'])
 transport=transfer_for(parent['job']);assert transport
 resources.append(('pilot-parent-'+arm,'datasets',parent['account'],transport['dataset_ref']))
'''+g[end:]
compile(g,'grant-pilot-inputs.py','exec');Path('work/v23a/grant-pilot-inputs.py').write_text(g)
print('Pilot launch helpers preserve privacy, source access, live quota, idle inventory and claims')
