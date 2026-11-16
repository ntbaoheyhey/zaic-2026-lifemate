import datetime,json,time,sys
from pathlib import Path
sys.path[:0]=['.worktrees/train/src','.worktrees/train/scripts']
import copy
import torch
from transformers import Qwen3Config,Qwen3ForCausalLM
from peft import LoraConfig,get_peft_model
from lifemate.cuda_cache import CudaPrefixCache
from v208_merge_probe import merge_without_embedding_drift
lock=Path('outputs/handoff/mac-model.lockdir');lock.mkdir()
try:
 torch.set_num_threads(1);torch.manual_seed(2026)
 config=Qwen3Config(vocab_size=67,hidden_size=32,intermediate_size=64,num_hidden_layers=2,num_attention_heads=2,num_key_value_heads=1,head_dim=16,max_position_embeddings=512,tie_word_embeddings=True,pad_token_id=0,eos_token_id=66)
 model=get_peft_model(Qwen3ForCausalLM(config),LoraConfig(r=4,lora_alpha=8,target_modules=['q_proj','k_proj','v_proj','o_proj','gate_proj','up_proj','down_proj','lm_head'],bias='none')).eval()
 for name,param in model.named_parameters():
  if 'lora_B' in name: torch.nn.init.normal_(param,mean=0,std=0.03)
 reference=copy.deepcopy(model)
 embedding_before=model.get_input_embeddings().weight.detach().clone()
 model=merge_without_embedding_drift(model)
 assert torch.equal(model.get_input_embeddings().weight,embedding_before)
 cache=CudaPrefixCache(chunk_size=8,exact_boundary=True)
 first=torch.tensor([[1,2,3,4,5,6,7,8]*3+[9,10,11]])
 second=torch.cat([first[:,:24],torch.tensor([[12,13,14,15,16,17,18,19,20]])],dim=1)
 mismatch=second.clone();mismatch[0,0]=21
 records=[]
 with torch.inference_mode():
  for label,tokens,boundary,expected_reuse in [('first',first,24,0),('extended',second,30,24),('mismatch',mismatch,30,0)]:
   working,reused=cache.prepare(model,tokens,tokens[0,:boundary].tolist(),time.monotonic()+30)
   direct=reference(input_ids=tokens,use_cache=False,logits_to_keep=1).logits
   import copy
   partial=model(input_ids=tokens[:,boundary:],past_key_values=copy.deepcopy(working),use_cache=True,logits_to_keep=1).logits
   delta=float((direct-partial).abs().max())
   cached=model.generate(tokens,past_key_values=working,max_new_tokens=5,do_sample=False)
   full=reference.generate(tokens,max_new_tokens=5,do_sample=False)
   equal=torch.equal(cached,full)
   assert delta<=1e-5 and equal and reused==expected_reuse
   assert cache.cache.get_seq_length()==boundary
   records.append({'case':label,'max_logit_difference':delta,'greedy_identical':equal,'reused_tokens':reused,'snapshot_tokens':cache.cache.get_seq_length()})
  cache.clear();assert cache.cache is None and cache.tokens==[]
 report={'time':datetime.datetime.now().astimezone().isoformat(),'status':'PASS_CPU_MERGE_CACHE_PARITY','model':'random tiny Qwen3 with nonzero all-linear/head LoRA','cases':records,'sample_reset_verified':True,'embedding_unchanged':True,'full_size_CUDA_quality_measured':False}
 Path('work/v208-i10/cpu-parity.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
finally:
 lock.rmdir()
