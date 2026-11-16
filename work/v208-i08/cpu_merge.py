"""Tiny PEFT fixture; no competition inputs, remote state or learned weights."""
import copy
import datetime
import json
import os
import warnings
from pathlib import Path

os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
import torch
import peft
import transformers
from peft import LoraConfig, get_peft_model
from transformers import Qwen3Config, Qwen3ForCausalLM

torch.set_num_threads(2)
lock = Path('outputs/handoff/mac-model.lockdir')
lock.mkdir()
(lock / 'owner.json').write_text(json.dumps({'pid': os.getpid(), 'job': 'v208-i08-tiny-cpu-merge'}))
try:
    torch.manual_seed(2026)
    config = Qwen3Config(vocab_size=64, hidden_size=32, intermediate_size=64,
                        num_hidden_layers=2, num_attention_heads=4,
                        num_key_value_heads=2, head_dim=8,
                        max_position_embeddings=64, tie_word_embeddings=True)
    base = Qwen3ForCausalLM(config)
    names = [name for name, layer in base.named_modules()
             if isinstance(layer, torch.nn.Linear) and ('.layers.' in name or name == 'lm_head')]
    with warnings.catch_warnings(record=True) as caught:
        model = get_peft_model(base, LoraConfig(task_type='CAUSAL_LM', r=4,
                               lora_alpha=8, lora_dropout=0, target_modules=names, bias='none'))
        with torch.no_grad():
            for name, param in model.named_parameters():
                if 'lora_B' in name:
                    param.normal_(mean=0, std=0.08)
        model.eval()
        inputs = torch.randint(0, 64, (20, 12))
        with torch.inference_mode():
            expected = model(inputs).logits
        before = model.get_input_embeddings().weight.detach().clone()
        rows = []
        for safe in (False, True):
            for untie in (False, True):
                candidate = copy.deepcopy(model)
                if untie:
                    head = candidate.get_output_embeddings().get_base_layer()
                    head.weight = torch.nn.Parameter(head.weight.detach().clone(), requires_grad=False)
                    candidate.config.tie_word_embeddings = False
                merged = candidate.merge_and_unload(safe_merge=safe).eval()
                with torch.inference_mode():
                    actual = merged(inputs).logits
                rows.append({'safe_merge': safe, 'untie_first': untie,
                             'max_logit_error': float((actual-expected).abs().max()),
                             'greedy_equal': bool(torch.equal(actual.argmax(-1), expected.argmax(-1))),
                             'embedding_equal': bool(torch.equal(before,merged.get_input_embeddings().weight)),
                             'embedding_max_change':float((before-merged.get_input_embeddings().weight).abs().max()),
                             'still_tied':merged.get_input_embeddings().weight.data_ptr()==merged.get_output_embeddings().weight.data_ptr()})
        warning_messages = sorted(set(str(w.message) for w in caught))
    passed = all(r['max_logit_error']<=1e-5 and r['greedy_equal'] and r['embedding_equal'] for r in rows if r['untie_first'])
    negative_detected = all(not r['embedding_equal'] and r['max_logit_error']>1e-5 for r in rows if not r['untie_first'])
    result = {'time':datetime.datetime.now().astimezone().isoformat(),'status':'PASS_CPU' if passed and negative_detected else 'FAIL_CPU',
              'torch':torch.__version__,'transformers':transformers.__version__,'peft':peft.__version__,
              'scope':'Tiny random CPU fp32 Qwen3 fixture; no full-size FP16, quality or runtime equivalence claim',
              'gpu_hours':0,'targets':names,'rows':rows,'warning_messages':warning_messages}
    Path('work/v208-i08/cpu-report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('warning_messages','targets')}))
    if not passed or not negative_detected: raise SystemExit(1)
finally:
    (lock / 'owner.json').unlink()
    lock.rmdir()
