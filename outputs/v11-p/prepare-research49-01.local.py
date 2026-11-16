"""Amend the still-unrun semantic experiment after MMR becomes BEST."""
import hashlib
import json
from pathlib import Path

from autopilot_state import atomic_write, locked, now

oldplan = Path('research/lifemate/v11-p-research33-plan.json')
oldscript = Path('outputs/v11-p/research33-semantic-heldout-01.local.py')
planpath = Path('research/lifemate/v11-p-research49-plan.json')
scriptpath = Path('outputs/v11-p/research49-semantic-heldout-01.local.py')
assert not planpath.exists() and not scriptpath.exists()
assert not Path('outputs/v11-p/research33-semantic-heldout-01.json').exists()
assert not Path('models/v11-p-semantic-small').exists()
plan = json.loads(oldplan.read_text())
plan.update(
    id='P11-Research49', created_at=now(),
    question='Does the unchanged, still-unrun Research33 semantic candidate pass the frozen CPU gates against BOTH original quota and current BEST MMR?',
    amendment_of=str(oldplan),
    reason='MMR was retained before this candidate was loaded or measured. Add the stronger current BEST control before observation; do not change the candidate or relax any gate.',
    priority='After P5 collection/Docker preparation and R heldout turns; shared Mac lock <=900s. No agent model. Stop if any gate fails.',
    control='Both original frozen PolicyBank quota and MMRQuotaBank, verified against all299 Research13 source-ID selections. Same tokenizer/render/input bank.',
    agent_gate='Only if both CPU comparisons pass: fresh matched current-MMR gold gain>=1; audio delta>0, CIlo>-.5, falseempty<=+2; Kaggle v7 retention before BEST. No reuse of E5 as sole quality control.',
    status='preregistered-before-weights-or-inference',
    preservation={
        'original_plan_sha256':hashlib.sha256(oldplan.read_bytes()).hexdigest(),
        'original_script_sha256':hashlib.sha256(oldscript.read_bytes()).hexdigest(),
        'candidate_algorithm_unchanged':True,
        'no_search_or_sweep':True,
    },
)
atomic_write(planpath,plan)
code=oldscript.read_text()
code=code.replace('Frozen research33;', 'Frozen research49 amendment;')
code=code.replace('from p11_fewshot_policy import PolicyBank','from p11_fewshot_policy import PolicyBank\nfrom p11_mmr_quota import MMRQuotaBank')
code=code.replace('v11-p-research33-plan.json','v11-p-research49-plan.json')
code=code.replace('research33-semantic-heldout-01.json','research49-semantic-heldout-01.json')
code=code.replace("'v11-p-semantic-heldout-01'","'v11-p-semantic-heldout-49'")
code=code.replace("assert bank.empty_threshold is None","assert bank.empty_threshold is None\nmmr = MMRQuotaBank(plan['bank'])\nassert mmr.examples == bank.examples")
code=code.replace("frozen = {(r['id'], r['mode']): r['arms']['quota'] for r in prior['details']}","frozen = {(r['id'], r['mode']): r['arms'] for r in prior['details']}")
code=code.replace("for arm in ['quota', 'semantic']}","for arm in ['quota', 'mmr', 'semantic']}")
code=code.replace("    wanted = {c['name'] for c in row['label']['tool_calls']}\n",'')
code=code.replace("[('quota', bank), ('semantic', dense)]","[('quota', bank), ('mmr', mmr), ('semantic', dense)]")
code=code.replace("            names = {n for rid in ids for n in examples[rid]['tool_names']}","            wanted = {c['name'] for c in row['label']['tool_calls']}\n            names = {n for rid in ids for n in examples[rid]['tool_names']}")
code=code.replace("            if arm == 'quota':\n                assert ids == frozen[key]['ids']", "            if arm in ('quota', 'mmr'):\n                prior_arm = 'mmr_quota' if arm == 'mmr' else arm\n                assert ids == frozen[key][prior_arm]['ids'], (key, arm)")
start=code.index("a, b = stats['quota'], stats['semantic']")
end=code.index("assert len(details) == 598",start)
gates=code[start:end]
gates=gates.replace("a, b = stats['quota'], stats['semantic']", "a, b = stats[reference], stats['semantic']")
gates=gates.replace("stability['quota']", "stability[reference]")
gates=gates.replace("gates = {", "comparison = {")
gates=gates.replace("assert set(gates) == set(plan['cpu_gate'])", "assert set(comparison) == set(plan['cpu_gate'])\ncomparisons[reference] = comparison")
replacement="comparisons = {}\nfor reference in ('quota', 'mmr'):\n"+'\n'.join('    '+line for line in gates.splitlines())+"\ngates = {f'{reference}.{key}': value for reference, values in comparisons.items() for key, value in values.items()}\n"
code=code[:start]+replacement+code[end:]
code=code.replace('assert len(details) == 598','assert len(details) == 897')
code=code.replace("'frozen_control_cases_verified': 299","'frozen_control_cases_verified': {'quota': 299, 'mmr': 299}")
compile(code,str(scriptpath),'exec')
scriptpath.write_text(code)
finding={'id':'P11-191','time':now(),'claim':'Preregister Research49 before semantic weights/load: preserve the original Research33 candidate exactly, add current retained MMR as second matched CPU control, require all original gates against both. No parameter search, model run, or quality claim; old plan and script preserved. Priority remains P5/Docker and R turns.','evidence':[str(planpath),str(scriptpath)],'status':'hypothesis'}
with locked('research/lifemate/P-FINDINGS.jsonl'):
    with Path('research/lifemate/P-FINDINGS.jsonl').open('a') as f:f.write(json.dumps(finding)+'\n')
print(json.dumps({'plan':str(planpath),'script':str(scriptpath),'compiled':True,'model_loaded':False}))
