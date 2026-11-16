"""Independently inspect adapter deltas and test the new acceptance refusal cases."""
import copy
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(root/'work/v27'),str(root/'.worktrees/ship/scripts'),str(root/'.worktrees/ship/src')]
from v28_parity_contract import load,sha,valid_p50,timing_authority
from v28_release_seal import qualification,aggregate
target=root/'outputs/handoff/v22/C/v27C-c720-ship-adapters-v28.json'
assert not target.exists()
changes=load(root/'work/v27/c720-ship-adapters-v28.json')
for item in changes:
    assert sha(root/item['source'])==item['source_sha256']
    assert sha(root/item['target'])==item['target_sha256']
    text=(root/item['source']).read_text()
    for old,new in item['replacements']:
        assert old in text
        text=text.replace(old,new)
    assert text==(root/item['target']).read_text()
    assert 'model_unavailable' not in text or 'c720-final' in item['target']
base=root/'outputs/release/v27-g1d-c720'
before=load(base/'context-v279/release.json')
original=(base/'qualification-v279/source/release.json').read_bytes()
review=load(root/'outputs/handoff/v22/C/v27C-c720-full-parity-v28.json')
assert review['verdict']=='GO' and review['separate_checker'] and not review['producer_metrics_read']
assert review['p50_identical']==632 and review['p50_permitted_prefixes']==2
assert review['prefix_states_reexecuted']==61
parity=load(root/review['parity_report'])
assert sha(root/review['parity_report'])==review['parity_sha256']
assert valid_p50(parity)
qualification(before,original,parity)
summary=aggregate(parity,review['parity_sha256'])
assert summary['p50_identical']==632 and summary['p50_permitted_prefixes']==2
assert summary['p30_unexplained']==0 and summary['notebook_predictions_identical']==317
assert not any('public_' in str(value) for value in summary.values())
authority=timing_authority(4,66)
assert authority['user_approved'] and not authority['numeric_gate_pass']
cases=[]
for label,modify in [
    ('old format',lambda r:r.update(format='v24-full634-parity')),
    ('false exact count',lambda r:r['p50'].update(identical=634)),
    ('unproved prefix',lambda r:r['p50']['differences'][0].update(permitted=False)),
    ('unknown timeout',lambda r:r['p50']['differences'][0].update(hard_timeout_confirmed=False)),
    ('notebook mismatch',lambda r:r['notebook'].update(predictions_identical=316)),
    ('unexplained P30',lambda r:r['p30'].update(unexpected=[{'id':'synthetic'}])),
    ('failed kit',lambda r:r['kit_validation']['p50'].update(exit_code=1)),
    ('wrong source',lambda r:r.update(source_commit='incorrect')),
]:
    bad=copy.deepcopy(parity);modify(bad)
    try:
        qualification(before,original,bad)
    except ValueError:
        cases.append(label)
    else:
        raise AssertionError('Unsafe qualification accepted: '+label)
source=load(base/'qualification-v279/source/release.json')
for name,pin in source['source_sha256'].items():
    if name.startswith('package/') and (name.endswith('.py') or name.endswith('.sh')):
        assert before['source_sha256'][name]==pin
testlog=root/'work/v27/test-v28-parity-contract.log'
assert 'Ran 5 tests' in testlog.read_text() and '\nOK\n' in testlog.read_text()
assert 'V28 approved timing exception and packaging contract' in (root/'research/lifemate/v27-LEARN.md').read_text()
report={'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'verdict':'GO','separate_checker':True,
    'scope':'Host-only parity/seal/C4 v28 adapters; real632identity+2verified prefixes and explicit timing acceptance. No image approval.',
    'adapters':{r['target']:r['target_sha256'] for r in changes},'negative_cases':cases,
    'contract_tests_sha256':sha(testlog),'parity_checker_sha256':sha(root/'outputs/handoff/v22/C/v27C-c720-full-parity-v28.json'),
    'timing_decision_sha256':authority['decision_sha256'],'source_changed':False}
target.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'verdict':'GO','adapters':4,'negative_cases':len(cases),'actual_p50_identity':632,'permitted_prefixes':2}))
