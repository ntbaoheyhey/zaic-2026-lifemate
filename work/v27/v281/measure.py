"""Recompute W4b raw public binding, kit validity and scored-file diversity."""
import base64,hashlib,json,sys,subprocess
from common import ROOT,HERE,REGISTRY,job,load,sha,write,now,check_public
from collect_public import identity,checked_terminal
from measure_public import raw
from v26a_public_results import validate_bindings

def measure(key,checker=False):
 name=job(key);work,_,_,claim=identity(name);col=work/'collected';collection=checked_terminal(col,claim)
 assert collection['remote_status']=='COMPLETE' and claim['status']=='done'
 plan,pre,files,parents,kernels=check_public(key,raw=False);spec=pre['checkpoint_spec']
 required={'input-provenance.json','wall-result.json',*[f'p{i}/public{s}' for i in (0,1) for s in ('.jsonl','.traces.jsonl','.run.json')]}
 assert required<=collection['files_sha256'].keys() and load(col/'wall-result.json')['exit_code']==0
 reference=json.loads(base64.b64decode(plan['files']['reference.json']));provenance=load(col/'input-provenance.json')
 assert provenance['job']==name and provenance['file_pins']==plan['pins']
 validate_bindings(plan,pre['input_bindings'],provenance.get('input_bindings',provenance.get('v26_input_bindings')))
 for i in (0,1):
  run=load(col/f'p{i}/public.run.json')
  assert run['spec_sha256']==plan['pins']['spec.json'] and run['reference_sha256']==plan['pins']['reference.json'] and run['source_sha256']==reference['source_sha256'] and run['fit_receipt']==reference['fit_receipt']
  assert run['status']=='complete' and run['samples']==317 and run['index']==i and run['watchdog_seconds']==50
 base=HERE/'results'/name;stage=base/('checker' if checker else 'producer');assert not stage.exists();stage.mkdir(parents=True)
 output=stage/'public.jsonl';validation=raw.assemble(raw.data,[col/'p0',col/'p1'],output);assert validation['samples']==634 and validation['kit_validation_exit']==0
 produced=base/'producer/public.jsonl'
 if checker:assert output.read_bytes()==produced.read_bytes()
 commit='453ae9f1f3cafd4485cefbbfa2f75db458786f77'
 source={n:hashlib.sha256(subprocess.check_output(['git','show',commit+':'+n],cwd=ROOT)).hexdigest() for n in raw.OVERLAYS};assert all(plan['pins'][n]==v for n,v in source.items())
 metadata=col/'remote-metadata-v1.json';assert sha(metadata)==collection['remote_metadata_sha256'] and 'NvidiaTeslaT4' in metadata.read_text()
 samples=raw.read_rows([raw.data/'public_test/public_test.jsonl']);catalog=load(raw.data/'public_test/public_test_tools_catalog.json');seen={a['id'] for a in load(raw.data/'train/train_tools_catalog.json')['apps']}
 traces=[col/f'p{i}/public.traces.jsonl' for i in (0,1)];predictions=raw.read_rows([output]);counts=raw.summarize(predictions,raw.read_rows(traces),samples,catalog,seen,raw.reference_predictions(traces),'t4')[0]
 identities=[]
 for item in raw.all_scored():
  other=raw.read_rows([ROOT/item['file']]);assert set(other)==set(predictions) and len(other)==634
  assert all(isinstance(v.get('state_hash'),str) and v['state_hash'] for v in other.values())
  same=sum(predictions[k]['state_hash']==other[k]['state_hash'] for k in other);identities.append({**item,'samples':634,'identical_final_states':same,'identity_pct':same*100/634})
 maximum=max(r['identity_pct'] for r in identities);reasons=[] if maximum<98 else ['Final-state identity>=98percent to a scored file']
 report={'time':now().isoformat(),'job':name,'verdict':'GO' if checker else 'PRODUCED_AWAIT_CHECKER','file':str(produced.relative_to(ROOT)),'sha256':sha(output),'kit_validation':validation,'spec':spec,'parents':[p[3] for p in parents],'plan_sha256':pre['plan_sha256'],'collection_sha256':sha(col/'collection.json'),'source_commit':commit,'source_sha256':source,'counters':counts,'scored_identity_comparisons':identities,'max_scored_identity_pct':maximum,'delivery_verdict':('NO-GO' if reasons else 'GO') if checker else 'AWAIT_CHECKER','delivery_reasons':reasons,'delivery_policy':'v28.1 W4b; A152 optional; timing is swap gate','public_score':None,'A152':{'status':'NOT_RUN_OPTIONAL_W4B'},'producer_metrics_read':False,'separate_checker':checker,'scope':'Raw public/binding/diversity only; no weight or image approval','measurement_source_sha256':sha(__file__)}
 target=ROOT/'outputs/handoff/v22/C'/('v27C-'+name+'-delivery-v281.json') if checker else stage/'measurement.json';write(target,report)
 print(json.dumps({k:report[k] for k in ('job','verdict','delivery_verdict','sha256','max_scored_identity_pct','counters')}))
if __name__=='__main__':measure(sys.argv[1],len(sys.argv)>2 and sys.argv[2]=='--checker')
