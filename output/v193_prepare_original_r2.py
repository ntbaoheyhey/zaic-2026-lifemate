"""Prepare a reviewable original-only proposal; never authorize or launch it."""
import copy,hashlib,json,math
from collections import Counter
from pathlib import Path
from transformers import AutoTokenizer
from v19_train_core import source_weights,validate_rows
b=Path('outputs/handoff/v19');old=b/'r2-mix-v193-01';out=b/'r2-original-proposal-v193-01';out.mkdir(exist_ok=False)
load=lambda p:json.loads(p.read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
proposal=load(old/'original-only-proposal.json');selection=load(old/'selection.json');sources=load(old/'base-sources.json')
assert sha(old/'base-native-pairs.jsonl')==proposal['base_pairs_sha256'] and sha(old/'selection.json')==proposal['selection_sha256']
rows=[json.loads(x) for x in (old/'base-native-pairs.jsonl').read_text().splitlines()]
config=load(b.parent/'v15/b-training-data-02/none/config.json')
config.update(id='R2-original-pilot-01',recipe='v19-R2',epochs=1,expected_pairs=len(rows),optimizer_updates=math.ceil(len(rows)/8),eligible_train_sources=config['allowed_sources'],allowed_sources=sorted(sources),sources=sources,heldout_families=selection['heldout_families'],source_balance='equal-groups-parents-variants',wall_budget_seconds=14400,training_budget_seconds=10800,save_reserve_seconds=300,versions={'torch':'2.11.0','transformers':'5.13.0','peft':'0.21.2','accelerate':'1.12.0','safetensors':'0.8.0','huggingface-hub':'1.10.1','flash-linear-attention':'0.6.0','fla-core':'0.6.0','bitsandbytes':'0.50.2'},checkpoint_policy={'planned_updates':60,'percentages':[50,75,100,125],'wall_seconds':43200,'retain_all':True})
config['provenance']={'selection_sha256':sha(old/'selection.json'),'base_pairs_sha256':sha(old/'base-native-pairs.jsonl'),'teacher_text_included':False,'original_frozen_parents_unchanged':True,'authorization':'PENDING user decision; failed paired-paraphrase recipe is not relaxed or retried'}
validate_rows(rows,config);weights=source_weights(rows,config);mass=Counter()
for r,w in zip(rows,weights,strict=True):mass[sources[r['source_id']]['group']]+=w
assert abs(mass['gold']-mass['synthetic'])<1e-8
covered={f for x in sources.values() if x['group']=='synthetic' for f in x['template_families']}
assert covered==set(selection['covered_families']) and not covered&set(selection['heldout_families'])
tokenizer=AutoTokenizer.from_pretrained('models/hf-qwen3.5-4b',local_files_only=True)
for r in rows:
 p=tokenizer.encode(r['prompt'],add_special_tokens=False);c=tokenizer.encode(r['completion'],add_special_tokens=False)
 assert len(p)==r['prompt_tokens'] and len(c)==r['completion_tokens'] and c[-1]==tokenizer.eos_token_id
(out/'pairs.jsonl').write_bytes((old/'base-native-pairs.jsonl').read_bytes());(out/'config.json').write_text(json.dumps(config,indent=2)+'\n')
audit={**proposal,'cpu_validation_passed':True,'training_ready':False,'launch_authorized':False,'pairs_sha256':sha(out/'pairs.jsonl'),'config_sha256':sha(out/'config.json'),'loss_mass':dict(mass),'all_rows_token_counts_verified':True,'heldout_family_overlap':0,'coverage_verified':len(covered)}
(out/'cpu-audit.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(audit))
