import json
import numpy as np
import torch
import peft
from transformers import AutoProcessor, Qwen3Config, Qwen3ForCausalLM
from transformers import AutoModelForMultimodalLM
torch.set_num_threads(2)
torch.manual_seed(2026)
cfg=Qwen3Config(vocab_size=32,hidden_size=16,intermediate_size=32,num_hidden_layers=1,num_attention_heads=2,num_key_value_heads=1,head_dim=8,max_position_embeddings=32)
model=Qwen3ForCausalLM(cfg).eval()
with torch.inference_mode():
    result=model(input_ids=torch.tensor([[1,2,3]]),use_cache=True)
assert tuple(result.logits.shape)==(1,3,32) and torch.isfinite(result.logits).all()
processor=AutoProcessor.from_pretrained('/asr',local_files_only=True,trust_remote_code=False)
prompt=processor.apply_chat_template([{'role':'system','content':''},{'role':'user','content':[{'type':'audio','audio':''}]}],add_generation_prompt=True,tokenize=False)+'language Vietnamese<asr_text>'
features=processor(text=[prompt],audio=[np.zeros(16000,dtype=np.float32)],return_tensors='pt',padding=True,audio_kwargs={'sampling_rate':16000})
assert all(torch.isfinite(v).all() for v in features.values() if isinstance(v,torch.Tensor))
report={'status':'PASS','network':'disabled','production_weights_loaded':False,'tiny_random_qwen3_forward':True,'asr_frontend':type(processor).__name__,'asr_feature_shapes':{k:list(v.shape) for k,v in features.items() if isinstance(v,torch.Tensor)},'torch':torch.__version__,'peft':peft.__version__}
open('/result/imports-and-forward.json','x').write(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
