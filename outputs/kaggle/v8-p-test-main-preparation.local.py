import copy,json,sys
from pathlib import Path
sys.path[:0]=['src','scripts']
from cuda_latency import digest
from lifemate.run_io import atomic_json
from prepare_merged_llm_audio import prepare
from kaggle_preflight import preflight
root=Path('outputs/kaggle/v8-p-main-preparation-preflight-01')
root.mkdir(exist_ok=False)
export=root/'synthetic-export';export.mkdir()
control=Path('outputs/kaggle/v7-c-asr2-a152-01')
best=copy.deepcopy(json.loads((control/'run.json').read_text())['best_snapshot'])
package=json.loads((control/'payload/package/package.json').read_text())
record={'status':'export-complete','platform':'kaggle','dtype':'torch.float16','base_model':package['model']['repo_id'],'base_revision':package['model']['revision'],'checkpoint':'synthetic-checkpoint','training_run_sha256':'1'*64,'checkpoint_sha256':{'adapter_model.safetensors':'2'*64},'merged_layer_sha256':{'synthetic':'3'*64},'merged_layers_verified':1,'base_parameters':4,'saved_tensor_elements':4,'files_sha256':{'LICENSE':'4'*64,'model.safetensors':'5'*64}}
atomic_json(export/'run.json',record)
atomic_json(export/'download-manifest.json',{'repo_id':record['base_model'],'revision':record['base_revision'],'conversion':record})
best.update(id='SYNTHETIC-PREFLIGHT-ONLY')
best['llm']={'model_key':package['model_key'],'precision':'float16','adapter':None,'fine_tuned':True,'base_model':record['base_model'],'base_revision':record['base_revision'],'training_run':'synthetic','training_run_sha256':record['training_run_sha256'],'selected_checkpoint':record['checkpoint'],'handoff_id':'synthetic','export_run_sha256':digest(export/'run.json')}
asr=copy.deepcopy(json.loads(Path('outputs/handoff/models.json').read_text())['models'][0]['kaggle_source']);asr['ref']='synthetic-owner/asr'
out=root/'prepared'
result=prepare(control,export,best,out,'synthetic-main-preflight','synthetic-owner/main',asr)
check=preflight(out/'kernel/notebook.ipynb',out/'dataset',[Path('outputs/kaggle/v7-b-asr2-epoch-01/results'),export])
atomic_json(root/'preflight-result.json',{**check,'synthetic_only':True,'main_model_verified':False,'remote_job_created':False})
result.update(status='SYNTHETIC-TEST-ONLY-DO-NOT-PUSH');atomic_json(out/'run.json',result)
print(json.dumps({'preflight_layouts':len(check['layouts']),'all_passed':all(x['passed'] for x in check['layouts']),'main_weights_downloaded':False,'model_loaded':False,'synthetic_only':True,'remote_job_created':False}))
