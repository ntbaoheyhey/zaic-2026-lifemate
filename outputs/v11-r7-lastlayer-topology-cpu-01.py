import inspect,json
from pathlib import Path
import mlx.core as mx
import mlx.nn as nn
from mlx.utils import tree_flatten
from mlx_lm.models.qwen3_5 import TextModel,TextModelArgs,Attention
from mlx_lm.tuner.utils import linear_to_lora_layers
from r11_mlx_backward_probe import configure_training_mode,lora_configuration,digest
from lifemate.run_io import atomic_json,timestamp
p=Path('outputs/v11-r7-lastlayer-topology-cpu-01.json');assert not p.exists()
config=json.loads(Path('models/v10-d-main-4bit/config.json').read_text())['text_config']
assert config['num_hidden_layers']==32 and config['full_attention_interval']==4 and config['layer_types'][-1]=='full_attention'
with mx.stream(mx.cpu):
 mx.random.seed(2026)
 args=TextModelArgs(hidden_size=64,intermediate_size=128,num_hidden_layers=32,num_attention_heads=4,num_key_value_heads=2,head_dim=16,vocab_size=128,linear_num_value_heads=4,linear_num_key_heads=2,linear_key_head_dim=16,linear_value_head_dim=16,full_attention_interval=4,tie_word_embeddings=True,partial_rotary_factor=0.5)
 model=TextModel(args);nn.quantize(model,group_size=32,bits=4);model.freeze();linear_to_lora_layers(model,1,lora_configuration(1)['lora_parameters']);prefix=configure_training_mode(model,True)
 names=[n for n,_ in tree_flatten(model.trainable_parameters())];trainlayers=[i for i,l in enumerate(model.layers) if list(tree_flatten(l.trainable_parameters()))]
 assert trainlayers==[31] and prefix==31 and not model.layers[-1].is_linear
 assert all('.layers.31.' in n and n.endswith(('.lora_a','.lora_b')) and '.linear_attn.' not in n for n in names)
 assert all(not l.training for l in model.layers[:-1]) and model.layers[-1].training
 assert len(names)==14
 # For a fixed frozen hidden-state input, the actual full-attention block has
 # identical forward and adapter gradients in eval/train. No recurrent CPU path.
 layer=model.layers[-1];x=mx.random.normal((1,8,64));mask=mx.triu(mx.full((8,8),-1e9),1)
 def loss(m):return mx.mean(m(x,mask).astype(mx.float32)**2)
 layer.eval();ev,eg=nn.value_and_grad(layer,loss)(layer);mx.eval(ev,eg)
 layer.train();tr,tg=nn.value_and_grad(layer,loss)(layer);mx.eval(tr,tg)
 a=dict(tree_flatten(eg));b=dict(tree_flatten(tg));diff=sum(mx.sum((a[n]-b[n]).astype(mx.float32)**2).item() for n in a);norm=sum(mx.sum(a[n].astype(mx.float32)**2).item() for n in a)
 assert norm>0 and diff==0 and ev.item()==tr.item()
 d={'time':timestamp(),'main_loaded':False,'device':'cpu','reduced_dimensions':True,'main_layers':32,'prefix_eval_layers':prefix,'trainable_layer_indices':trainlayers,'trainable_tensor_names':names,'trainable_tensors':len(names),'gdn_trainable':False,'standalone_attention_forward_absolute_difference':abs(ev.item()-tr.item()),'standalone_attention_gradient_relative_l2':(diff/norm)**0.5,'gate_pass':True,'source_sha256':{'installed_qwen3_5.py':digest(inspect.getfile(Attention)),'scripts/r11_mlx_backward_probe.py':digest('scripts/r11_mlx_backward_probe.py'),'models/v10-d-main-4bit/config.json':digest('models/v10-d-main-4bit/config.json')},'scope':'Topology plus isolated reduced-dimension final-block train/eval parity only. Not main model whole-prompt feasibility,not LoRA16 parity,not quality.'}
 atomic_json(p,d);print(json.dumps({k:d[k] for k in ['gate_pass','prefix_eval_layers','trainable_tensors','standalone_attention_gradient_relative_l2']}))
