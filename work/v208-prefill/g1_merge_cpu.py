import copy,datetime,json,sys,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path[:0]=['.worktrees/train/scripts','.worktrees/train/src']
import torch
from transformers import Qwen3Config,Qwen3ForCausalLM
from peft import LoraConfig,get_peft_model
from v20_g1_evaluate import attach_adapter,inference_stack
lock=Path('outputs/handoff/mac-model.lockdir');lock.mkdir()
try:
 torch.set_num_threads(1);torch.manual_seed(2026)
 config=Qwen3Config(vocab_size=67,hidden_size=32,intermediate_size=64,num_hidden_layers=2,num_attention_heads=2,num_key_value_heads=1,head_dim=16,max_position_embeddings=128,tie_word_embeddings=True,pad_token_id=0,eos_token_id=66)
 base=Qwen3ForCausalLM(config).eval();trained=get_peft_model(copy.deepcopy(base),LoraConfig(task_type='CAUSAL_LM',r=4,lora_alpha=8,target_modules=['q_proj','k_proj','v_proj','o_proj','gate_proj','up_proj','down_proj','lm_head'],bias='none')).eval()
 for name,param in trained.named_parameters():
  if 'lora_B' in name:torch.nn.init.normal_(param,mean=0,std=0.03)
 tokens=torch.tensor([[1,2,3,4,5,6,7,8]*2]);rows=[]
 with tempfile.TemporaryDirectory() as tmp:
  trained.save_pretrained(tmp)
  for alpha in [0.5,0.75,1.0]:
   samples=[]
   for transform in ['unmerged','untied-merge-i08']:
    spec={'alpha':alpha}
    if transform!='unmerged':spec['inference_transform']=transform
    sample=SimpleNamespace(backend=SimpleNamespace(model=copy.deepcopy(base)),asr_count=0)
    settings={'fit_spec':spec,'training':'tiny-random-fixture','model':'tiny-random-fixture'}
    with patch('v20_g1_evaluate.verify_fit_checkpoint',return_value=(Path(tmp),{})):attach_adapter(sample,settings)
    samples.append(sample)
   with torch.inference_mode():
    left,right=[s.backend.model(tokens,use_cache=False).logits for s in samples]
    delta=float((left-right).abs().max());assert delta<=1e-5
    generated=[s.backend.model.generate(tokens,max_new_tokens=5,do_sample=False) for s in samples]
    assert torch.equal(*generated) and samples[0].fit_receipt!=samples[1].fit_receipt
    assert samples[1].merge_receipt['unchanged'] and samples[0].merge_receipt is None
    assert torch.equal(samples[1].backend.model.get_input_embeddings().weight,base.get_input_embeddings().weight)
   rows.append({'alpha':alpha,'max_logit_difference':delta,'identical_greedy':True,'embedding_unchanged':True,'distinct_fit_receipt':True})
 result={'time':datetime.datetime.now().astimezone().isoformat(),'status':'PASS_CPU_G1_MERGE','tiny_random_only':True,'rows':rows,'actual_source':'v20_g1_evaluate.attach_adapter','full_size_heldout_measured':False}
 Path('work/v208-prefill/g1-merge-cpu.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
finally:
 lock.rmdir()
