import json,sys,torch
from pathlib import Path
from transformers import AutoConfig,AutoModelForMultimodalLM,AutoTokenizer
from peft import LoraConfig,TaskType,get_peft_model
sys.path.insert(0,"training")
from train_lora_cuda import selected_modules,verify_bundle
from completion_dataset import load_completion_dataset
bundle=Path("training")
manifest,config=verify_bundle(bundle)
model_path=Path("lifemate/models/llm")
tokenizer=AutoTokenizer.from_pretrained(model_path,local_files_only=True,trust_remote_code=False)
counts={}
for part,name in [("train","train.jsonl"),("train-heldout","train-heldout.jsonl")]:
 ds=load_completion_dataset(bundle/name,tokenizer,bundle/"partition.json",bundle/"original-train-only.json",part,config["max_seq_length"])
 for i in range(len(ds)):ds.process(ds[i])
 counts[part]=len(ds)
hf_config=AutoConfig.from_pretrained(model_path,local_files_only=True,trust_remote_code=False)
with torch.device("meta"):
 model=AutoModelForMultimodalLM.from_config(hf_config)
 base_count=sum(p.numel() for p in model.parameters())
 names=selected_modules([n for n,m in model.named_modules() if isinstance(m,torch.nn.Linear)],config["lora"]["keys"],hf_config.text_config.num_hidden_layers,config["num_layers"])
 model=get_peft_model(model,LoraConfig(task_type=TaskType.CAUSAL_LM,r=config["lora"]["rank"],lora_alpha=config["lora"]["alpha"],lora_dropout=config["lora"]["dropout"],target_modules=names,bias="none"))
 adapter=sum(p.numel() for p in model.parameters() if p.requires_grad)
 assert len(names)==config["expected_modules"] and adapter==config["expected_adapter_parameters"]
 assert all(p.device.type=="meta" for p in model.parameters())
print(json.dumps({"kind":"CPU tokenization/meta-only adapter audit","dataset_rows":counts,"target_modules":len(names),"adapter_parameters":adapter,"base_parameters":base_count,"torch":torch.__version__,"transformers":__import__("transformers").__version__,"peft":__import__("peft").__version__,"pretrained_weights_loaded":False,"forward_or_training_steps":0}))
