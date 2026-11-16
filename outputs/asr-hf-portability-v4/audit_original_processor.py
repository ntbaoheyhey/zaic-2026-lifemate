import importlib.util,numpy as np
from pathlib import Path
base=Path('outputs/asr-hf-portability-v4')
f=base/'reference-package/qwen_asr/core/transformers_backend/processing_qwen3_asr.py'
s=importlib.util.spec_from_file_location('reference_asr_processor',f);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
p=m.Qwen3ASRProcessor.from_pretrained('models/hf-qwen3-asr-original',local_files_only=True,trust_remote_code=False)
msgs=[{'role':'system','content':''},{'role':'user','content':[{'type':'audio','audio':''}]}]
prompt=p.apply_chat_template(msgs,add_generation_prompt=True,tokenize=False)+'language Vietnamese<asr_text>'
arrays={}
for i,n in enumerate([1600,16000,32000,24001]):
 audio=(0.2*np.sin(np.arange(n,dtype=np.float32)*2*np.pi*440/16000)).astype(np.float32)
 padded=np.pad(audio,(0,max(0,8000-n)))
 x=p(text=[prompt],audio=[padded],return_tensors='np',padding=True)
 for k,v in x.items():arrays[f'{i}_{k}']=np.asarray(v)
 print('reference synthetic case',i,{k:tuple(np.asarray(v).shape) for k,v in x.items()})
np.savez(base/'processor-original-inputs.npz',**arrays)
