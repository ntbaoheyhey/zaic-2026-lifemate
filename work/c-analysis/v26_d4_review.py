"""Review D4 stage metadata with actual sealed inputs, without inference."""
import copy
import hashlib
import json
import sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

BASE=Path(__file__).resolve().parents[2]
MAIN=Path('/Users/bao/Documents/ChatGPT/zaic')
H=BASE/'outputs/handoff/v22'
SNAP=BASE/'work/c-analysis/v26D-79f4ce96'
sys.path[:0]=[str(SNAP/'scripts'),str(SNAP/'src')]
from v26_measure import revised_public
from v208_public_worker import bound_public_manifest
from v26_a152_worker import validate
from v26_kaggle import sealed
from v22_assets import expand_assets

def load(p):
    return json.loads(p.read_text())
def digest(value):
    return hashlib.sha256(value).hexdigest()
def sha(p):
    return digest(p.read_bytes())
request=load(H/'D2C.json')['D4_measurement_authorization_review']
assert request['commit']=='79f4ce967c908fcaafbc0d3aaf8262995f2904fb'
assert sha(BASE/request['diff'])==request['diff_sha256']
original_path=MAIN/'outputs/kaggle/v25a-f5-1996c59b1a-both-01/launch/plan.local.json'
original=load(original_path)
original_pin=sha(original_path)
locations=load(H/'C/v26D-D4-input-manifest-locations-r2.json')
preflight=load(BASE/request['runtime_preflight'])
assert sha(BASE/request['runtime_preflight'])==request['runtime_preflight_sha256']
expected={(v['variant'],v['index']):v['bound_manifest_sha256'] for v in preflight['F5_public_original_manifest_bindings']}
checks=[]
for variant in ['off','recovery','all']:
    first=revised_public(original,SNAP,variant,'v26d-c-audit',stage='D3')
    second=revised_public(original,SNAP,variant,'v26d-c-audit',stage='D4')
    normalized=copy.deepcopy(second)
    normalized['v26_authorization']=first['v26_authorization']
    normalized['paired_shard']['v26_authorization']=first['paired_shard']['v26_authorization']
    assert first==normalized
    for a,b in [(first,second),(first['paired_shard'],second['paired_shard'])]:
        raw=(MAIN/locations[a['input_manifest_sha256']]).read_bytes()
        assert digest(raw)==a['input_manifest_sha256']
        bound=bound_public_manifest(raw,b)
        assert bound_public_manifest(raw,a)==bound
        before,after=json.loads(raw),json.loads(bound)
        changes=sorted(k for k in before.keys()|after.keys() if before.get(k)!=after.get(k))
        assert changes==['reference_sha256','spec_sha256']
        assert digest(bound)==expected[(variant,b['index'])]
        checks.append({'variant':variant,'index':b['index'],'original_manifest_sha256':digest(raw),'bound_manifest_sha256':digest(bound),'changed_keys':changes,'D3_D4_bound_bytes_identical':True})
        for corrupt in ['manifest','target_pin','authorization']:
            broken=copy.deepcopy(b)
            payload=raw
            if corrupt=='manifest':payload=raw+b' '
            if corrupt=='target_pin':broken['pins']['spec.json']='0'*64
            if corrupt=='authorization':broken['v26_authorization']='USER-APPROVED v26-D D5'
            try:
                bound_public_manifest(payload,broken)
            except ValueError:
                pass
            else:
                raise AssertionError('corrupted_binding_accepted:'+corrupt)
for stage in ['D5','unknown',None]:
    try:
        revised_public(original,SNAP,'off','v26d-c-audit',stage=stage)
    except ValueError:
        pass
    else:
        raise AssertionError('unsupported_stage_accepted')
launch=MAIN/'outputs/kaggle/v26d-f5-a152-off-01/launch'
sealed_plan,sealed_pre,_=sealed(launch)
assert sealed_pre['original_plan_sha256']==original_pin
assert sealed_plan['authorization']=='USER-APPROVED v26-D D4'
expanded=expand_assets(sealed_plan,launch.parent/'shared-assets')
validate(expanded)
assert not any(expanded['v26_flags'].values())
assert expanded['hard_wall_seconds']==5400 and expanded['samples']==152
for name,pin in sealed_pre['source_overlay_sha256'].items():
    assert expanded['pins'][name]==pin==sha(SNAP/name)
for stage in ['D3','D4']:
    revised={**expanded,'authorization':'USER-APPROVED v26-D '+stage}
    validate(revised)
negative=[]
for key,value in [('authorization','USER-APPROVED v26-D D5'),('training',True),('promotion',True),('hard_wall_seconds',5401),('samples',151),('evaluation_labels_uploaded',True),('final_states_uploaded',True)]:
    try:
        validate({**expanded,key:value})
    except ValueError:
        negative.append(key)
    else:
        raise AssertionError('actual_sealed_guard_bypassed:'+key)
assert sha(original_path)==original_pin
assert sha(launch/'plan.local.json')==sealed_pre['plan_sha256']
report={'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'status':'PASS','request_time':request['time'],'commit':request['commit'],'diff_sha256':request['diff_sha256'],'F5_original_plan_sha256':original_pin,'public_manifest_checks':checks,'A152':{'plan_sha256':sealed_pre['plan_sha256'],'expanded_files':len(expanded['files']),'validation':'PASS','stage':'D4','flags':'all_off','samples':152,'hard_wall_seconds':5400,'source_overlay_matches':True,'negative_guard_checks_rejected':negative},'no_model_loaded':True,'no_network':True,'no_existing_inputs_changed':True,'scope':'Metadata and source binding only; no GPU, public delivery, frozen-controller or Docker GO.'}
with (H/'C/v26D-D4-independent-preflight.json').open('x') as f:
    json.dump(report,f,indent=2);f.write(chr(10))
print(json.dumps({k:v for k,v in report.items() if k!='public_manifest_checks'}))
