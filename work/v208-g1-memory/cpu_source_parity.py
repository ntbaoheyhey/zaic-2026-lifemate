"""Autocast parity with FP32 LoRA and checkpoint recomputation; no task data."""
import copy,datetime,json,os
from contextlib import nullcontext
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
import torch,peft,transformers
from peft import LoraConfig,get_peft_model
from peft.helpers import disable_input_dtype_casting
from peft.tuners.lora.layer import LoraLayer
from transformers import Qwen3Config,Qwen3ForCausalLM
lock=Path('outputs/handoff/mac-model.lockdir');lock.mkdir()
(lock/'owner.json').write_text(json.dumps({'pid':os.getpid(),'job':'v208-g1-autocast-cpu'}))
try:
 import ast,sys
 sys.path[:0]=[str(Path.cwd()/'.worktrees/train/scripts'),str(Path.cwd()/'.worktrees/train/src')]
 from v20_g0_cuda import assistant_logits
 tree=ast.parse(Path('.worktrees/train/scripts/v20_g0_cuda.py').read_text())
 block=next(n for n in ast.walk(tree) if isinstance(n,ast.With) and any(isinstance(i.context_expr,ast.Call) and isinstance(i.context_expr.func,ast.Name) and i.context_expr.func.id=='disable_input_dtype_casting' for i in n.items))
 for n in ast.walk(block):
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='autocast':n.args[0]=ast.Constant(value='cpu')
 code=compile(ast.fix_missing_locations(ast.Module(body=[block],type_ignores=[])),'actual-trainer-fp16-block','exec')
 class Scaler:
  def scale(self,value):return value
 torch.set_num_threads(2);torch.manual_seed(2026)
 config=Qwen3Config(vocab_size=64,hidden_size=32,intermediate_size=64,num_hidden_layers=2,num_attention_heads=4,num_key_value_heads=2,head_dim=8,max_position_embeddings=64,tie_word_embeddings=True)
 base=Qwen3ForCausalLM(config).half()
 names=[n for n,m in base.named_modules() if isinstance(m,torch.nn.Linear) and ('.layers.' in n or n=='lm_head')]
 model=get_peft_model(base,LoraConfig(task_type='CAUSAL_LM',r=4,lora_alpha=8,lora_dropout=0,target_modules=names,bias='none'))
 with torch.no_grad():
  for n,p in model.named_parameters():
   if 'lora_B' in n:p.normal_(std=0.02)
 ids=torch.randint(0,64,(2,31));targets=torch.randint(0,64,(2,31))
 records=[];values={}
 for optimized in (False,True):
  candidate=copy.deepcopy(model)
  candidate.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
  candidate.enable_input_require_grads();candidate.config.use_cache=False;candidate.train()
  allocated=[]
  for layer in candidate.modules():
   if isinstance(layer,LoraLayer):
    original=layer._cast_input_dtype
    def observe(x,dtype,original=original):
     result=original(x,dtype)
     if x is not None and result is not x and result.data_ptr()!=x.data_ptr():allocated.append(result.numel()*result.element_size())
     return result
    layer._cast_input_dtype=observe
  input_ids=ids[0].tolist()
  scope={'model':candidate,'row':{'input_ids':input_ids,'labels':[-100]+input_ids[1:]},'cfg':{'lora_input_autocast':optimized},'torch':torch,'assistant_logits':assistant_logits,'disable_input_dtype_casting':disable_input_dtype_casting,'scaler':Scaler()}
  exec(code,scope)
  logits,loss=scope['logits'],scope['loss']
  grads={n:p.grad.detach().clone() for n,p in candidate.named_parameters() if p.requires_grad}
  values[optimized]={'logits':logits.detach(),'loss':loss.detach(),'grads':grads}
  assert all(p.dtype==torch.float32 for p in candidate.parameters() if p.requires_grad)
  assert all(torch.isfinite(g).all() for g in grads.values())
  assert all(layer.cast_input_dtype_enabled for layer in candidate.modules() if isinstance(layer,LoraLayer))
  records.append({'disable_redundant_cast':optimized,'loss':float(loss.detach()),'input_cast_bytes':sum(allocated),'input_cast_count':len(allocated),'FP32_adapter_gradients':True,'context_restored':True})
 error=max(float((values[True]['grads'][k]-values[False]['grads'][k]).abs().max()) for k in values[False]['grads'])
 logit_error=float((values[True]['logits']-values[False]['logits']).abs().max())
 loss_error=float((values[True]['loss']-values[False]['loss']).abs())
 passed=error==0 and logit_error==0 and loss_error==0 and records[0]['input_cast_bytes']>0 and records[1]['input_cast_bytes']==0
 report={'time':datetime.datetime.now().astimezone().isoformat(),'status':'PASS_CPU_AUTOCAST_PARITY' if passed else 'FAIL_CPU','torch':torch.__version__,'peft':peft.__version__,'transformers':transformers.__version__,'actual_training_forward_backward_block':True,'checkpointing':True,'autocast':'CPU float16','max_logit_error':logit_error,'loss_error':loss_error,'max_gradient_error':error,'rows':records,'gpu_memory_reduction_measured':False}
 Path('work/v208-g1-memory/cpu-source-parity.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
 if not passed:raise SystemExit(1)
finally:
 (lock/'owner.json').unlink();lock.rmdir()
