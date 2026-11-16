"""Read-only exposure audit of a frozen recipe, not a training intervention."""
import collections
import json
import random
import re
from pathlib import Path

from autopilot_state import atomic_write, now
from cuda_latency import digest
from lifemate.data import tools_from_catalog
from lifemate.native_agent import parse_native_plan

planpath=Path('research/lifemate/v11-p-research51-plan.json')
plan=json.loads(planpath.read_text())
out=Path('outputs/v11-p/research51-bill-binding-exposure-01.json')
assert not out.exists()
for p,h in plan['input_sha256'].items():assert digest(p)==h,p
pilot=json.loads(Path('outputs/kaggle/v11-r5-cuda-pilot-01/cuda-pilot.json').read_text())
allowed=set(pilot['allowed_sources']);excluded=set(pilot['excluded_sources'])
assert not allowed&excluded
config=pilot['config'];assert config['seed']==2026 and config['accumulation']==4 and config['checkpoint_steps']==[4,8]
catalog=tools_from_catalog(Path('../../../Downloads/train+public_test'),'train')
boundary='Kết thúc các ví dụ train độc lập. Chỉ xử lý yêu cầu thật dưới đây với CURRENT CONTEXT và lịch sử của yêu cầu thật; không dùng dữ liệu trong ví dụ làm tham chiếu.'
parsed=[]
with Path('outputs/v11-r5-mixed-e5-cpu-01/train-ready.jsonl').open() as f:
    for line in f:
        row=json.loads(line)
        assert row['source_id'] in allowed and not ({row['source_id']}|set(row['demonstration_sources']))&excluded
        assert row['completion'].strip().endswith('<|im_end|>')
        calls,_=parse_native_plan(row['completion'].strip().removesuffix('<|im_end|>').rstrip(),catalog)
        targets=[c for c in calls if c['name']=='banking.transfer']
        record={k:row[k] for k in ['id','source_id','trajectory_id','completion_tokens','terminal']}
        record.update(transfer_targets=len(targets),bill_bindings=[],has_bill_results=False)
        if targets:
            assert row['prompt'].count(boundary)==1
            actual=row['prompt'].split(boundary,1)[1]
            responses=[json.loads(s) for s in re.findall(r'<tool_response>\s*(.*?)\s*</tool_response>',actual,re.S)]
            bill_lists=[r['bills'] for r in responses if isinstance(r,dict) and isinstance(r.get('bills'),list)]
            record['has_bill_results']=bool(bill_lists)
            # Most recent observed list is what is currently visible; no demonstration data.
            bills=bill_lists[-1] if bill_lists else []
            for target in targets:
                amount=target['arguments'].get('amount')
                matches=[b for b in bills if b.get('amount')==amount]
                if matches:
                    record['bill_bindings'].append({'amount':amount,'matching_bill_types':sorted({b['type'] for b in matches}),
                      'unique_bill_match':len(matches)==1,'bill_count':len(bills),
                      'different_amount_distractors':sum(b.get('amount')!=amount for b in bills),
                      'distinct_bill_types':len({b.get('type') for b in bills})})
        parsed.append(record)
assert len(parsed)==5935

def summary(indices):
    rows=[parsed[i] for i in indices]
    transfer=[r for r in rows if r['transfer_targets']]
    binding=[r for r in transfer if r['bill_bindings']]
    return {'pairs':len(rows),'sources':len({r['source_id'] for r in rows}),
      'transfer_target_pairs':len(transfer),'transfer_target_sources':len({r['source_id'] for r in transfer}),
      'bill_observation_transfer_pairs':sum(r['has_bill_results'] for r in transfer),
      'bill_amount_binding_pairs':len(binding),'bill_amount_binding_sources':len({r['source_id'] for r in binding}),
      'bill_amount_binding_trajectories':len({r['trajectory_id'] for r in binding}),
      'unique_bill_target_bindings':sum(b['unique_bill_match'] for r in binding for b in r['bill_bindings']),
      'bindings_with_other_amounts':sum(b['different_amount_distractors']>0 for r in binding for b in r['bill_bindings']),
      'target_bill_types':dict(collections.Counter(t for r in binding for b in r['bill_bindings'] for t in b['matching_bill_types'])),
      'completion_tokens_in_binding_pairs':sum(r['completion_tokens'] for r in binding)}

order=list(range(len(parsed)));random.Random(config['seed']).shuffle(order)
prefixes={str(step*config['accumulation']):summary(order[:step*config['accumulation']]) for step in config['checkpoint_steps']}
prior=json.loads(Path('outputs/v11-p/research43-pilot-temporal-exposure-01.json').read_text())
assert [parsed[i]['id'] for i in order[:32]]==prior['sampled_ids']
mix=json.loads(Path('outputs/v11-r5-mixed-e5-cpu-01/report.json').read_text())
arm_by_id={}
for arm_name,folder in [('main','outputs/v11-r5-render-main-e5-01'),('R4','outputs/v11-r5-render-r4-grounded-e5-02'),('R3','outputs/v11-r5-render-r3-reviewed-e5-01')]:
    path=Path(folder)/'train-ready.jsonl'
    assert digest(path)==mix['input_sha256'][str(path)]
    with path.open() as f:
        for line in f:
            rid=json.loads(line)['id']
            assert rid not in arm_by_id
            arm_by_id[rid]=arm_name
assert len(arm_by_id)==len(parsed) and set(arm_by_id)=={r['id'] for r in parsed}
arm=lambda r:arm_by_id[r['id']]
report={'time':now(),'plan':str(planpath),'plan_sha256':digest(planpath),'input_sha256':plan['input_sha256'],
  'all':summary(range(len(parsed))), 'checkpoint_prefixes':prefixes,
  'by_recipe_arm':{a:summary([i for i,r in enumerate(parsed) if arm(r)==a]) for a in sorted({arm(r) for r in parsed})},
  'model_loaded':False,'recipe_changed':False,'excluded_sources_verified':True,'original32prefix_reproduced':True,
  'limitations':['Matching target and observed bill amount is supervision exposure, not a new semantic correctness or learning claim.',
                 'Repeated gold/audio/grounded trajectories are not independent sources; source counts separate.',
                 'No target label from heldout/dev/validation/public was read; no sampling recipe or model was changed.']}
for p,h in plan['input_sha256'].items():assert digest(p)==h,p
atomic_write(out.with_suffix('.details.json'),{'bindings':[r for r in parsed if r['bill_bindings']],
             'pilot32':[parsed[i] for i in order[:32]]})
atomic_write(out,report)
print(json.dumps({k:v for k,v in report.items() if k not in ['input_sha256']},ensure_ascii=False))
