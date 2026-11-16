"""Reuse the verified private launcher for the three authorized passing pilots."""
from pathlib import Path

s = Path('work/v23a/launch-idle-pilot.py').read_text()

def replace(old, new):
    global s
    assert old in s, old
    s = s.replace(old, new)

replace('v23A-idle-pilot-inputs.json', 'v23A-idle-continuation-inputs.json')
replace("assert plan['pilot']['variant']==a.arm and plan['pilot']['max_sources']==120 and plan['config']['watchdog_seconds']==50", """assert 'pilot' not in plan and plan['config']['arm_name']==a.arm and plan['config']['watchdog_seconds']==50
decision=load(bus/'v23A-idle-pilot-verdicts.json')['decisions'][record['pilot_variant']]
assert decision['status']=='COMPLETE' and decision['value']=='pass' and all(decision['checks'].values())
assert decision==record['pilot_decision']==plan['pilot_continuation']['verdict']
assert decision['job']==record['pilot_resume_job']==plan['resume']['parent_job']
assert plan['hard_wall_seconds']+plan['pilot_continuation']['pilot_elapsed_seconds']<=39600
parent_path=Path('outputs/kaggle')/record['pilot_resume_job']/'launch/plan.local.json'
assert sha(parent_path)==record['parent_plan_sha256']
parent_plan=load(parent_path)
for field in ['arm','pool_pins','planned_updates','synth_batch_snapshot']:
    assert plan['config'].get(field)==parent_plan['config'].get(field)""")
replace("0<plan['hard_wall_seconds']<=7200", "0<plan['hard_wall_seconds']<=39600")
replace("{'P-F5-CTL':'acc17','P-F5syn':'acc8','P-D1-seed2':'acc9','P-D5-seed2':'acc18','P-D2-seed2':'acc6'}", "{'F5syn':'acc8','D1-seed2':'acc9','D5-seed2':'acc18'}")
replace("assert a.account not in ['acc3','acc4','acc13','acc19','acc20']", """assert a.account not in ['acc3','acc4','acc6','acc13','acc17','acc19','acc20']
assert a.account not in {account for pair in load(bus/'v23A-A3-public-plan.json')['eval_pairs'] for account in pair}""")
replace("assert released['status']=='AVAILABLE_TO_A' and now()<datetime.datetime.fromisoformat(released['available_until'])", "assert released['status']=='AVAILABLE_TO_A' and now()+datetime.timedelta(seconds=plan['hard_wall_seconds'],minutes=25)<datetime.datetime.fromisoformat(released['available_until'])")
replace("assert not plan.get('resume') or plan['resume']['parent_job']=='v22a-f5-fri-seg01-r02'", "assert plan['resume']['parent_job']==record['pilot_resume_job']")
replace("assert plan['pilot']['criterion']==record['pilot']['criterion']", "assert plan['pilot_continuation']['parent_job']==record['pilot_resume_job']")
replace("parent['job']=='v22a-f5-fri-seg01-r02'", "parent['job']==record['pilot_resume_job']")
replace("assert a.account not in ['acc3','acc4'], 'Preserve the first eval pair; second pair returns after <=2h pilots'", "assert a.account not in ['acc3','acc4','acc6','acc17'], 'Preserve both eval pairs'")
replace("assert plan['hard_wall_seconds']<=7200", "assert plan['hard_wall_seconds']+plan['pilot_continuation']['pilot_elapsed_seconds']<=39600")
replace(';120-source pilot;2h cap;registered matched-control gates;exact optimizer/cosine;claim before push.', ';passed pilot exact continuation;pilot plus continuation<=11h;frozen pools;claim before push.')
replace('v23-A 09:30 IDLE PILOT120 ', 'v23-A 09:30 PASSED PILOT CONTINUATION ')
replace('collect matched H20/A152/SYNTH_HOLD;long continuation only afterpass.', 'retain exact optimizer/cosine;collect public checkpoints;preserve both eval pairs.')
compile(s, 'launch-idle-continuation.py', 'exec')
Path('work/v23a/launch-idle-continuation.py').write_text(s)
g = Path('work/v23a/grant-idle-pilot-inputs.py').read_text().replace('v23A-idle-pilot-inputs.json', 'v23A-idle-continuation-inputs.json')
compile(g, 'grant-idle-continuation-inputs.py', 'exec')
Path('work/v23a/grant-idle-continuation-inputs.py').write_text(g)
print('Prepared continuation operations; both eval pairs preserved; no GPU action')
