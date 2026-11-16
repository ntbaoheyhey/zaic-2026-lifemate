import copy,hashlib,json,math
from collections import defaultdict,Counter
from pathlib import Path
from transformers import AutoTokenizer
from v19_family_holdout import families,partition_tasks
from v19_synthetic import load_runtime
from v19_synthetic_training import verified_trajectory,render_complete
from lifemate.data import tools_from_catalog
repo=Path.cwd();b=repo/'outputs/handoff/v19';out=b/'r2-mix-v193-01';out.mkdir(exist_ok=True);assert not list(out.iterdir())
rank=lambda sid:hashlib.sha256(('v193-R2-subset:'+sid).encode()).hexdigest()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
gold_root=b.parent/'v15/b-training-data-02/none';goldconfig=json.loads((gold_root/'config.json').read_text());gold=defaultdict(list)
for line in (gold_root/'pairs.jsonl').read_text().splitlines():
 r=json.loads(line);gold[r['source_id']].append(r)
assert len(gold)==931 and set(gold)==set(goldconfig['allowed_sources'])
aug=[json.loads(x) for x in (b/'b1-value20-v193-01/accepted-trajectories.jsonl').read_text().splitlines()];assert len(aug)==19
# Whole-source slots are frozen before any paraphrase is available.
chosen_gold={x['parent_id'] for x in aug};gold_count=sum(len(gold[x]) for x in chosen_gold)
aug_count=sum(len(t['steps'])+(t['steps'][-1]['action']['name']!='sys.ask_missing_info') for t in aug)
assert gold_count+aug_count<=320
for sid in sorted(set(gold)-chosen_gold,key=rank):
 if gold_count+aug_count+len(gold[sid])<=320:chosen_gold.add(sid);gold_count+=len(gold[sid])
tasks=[];outcomes={}
for d in ('u2-pilot50-v192b-03','u2-scale1900-v192b-01'):
 tasks+=json.loads((b/d/'tasks.json').read_text());outcomes.update({o['id']:o for o in json.loads((b/d/'outcomes.json').read_text())})
partition=json.loads((b/'u11-fam120-v193-01/family-partition.json').read_text());train,excluded=partition_tasks(tasks,partition);byid={t['id']:t for t in train}
count=lambda t:len(t['reference_calls'])+(t['reference_calls'][-1]['name']!='sys.ask_missing_info')
selected=set();covered=set();synt_count=0
for family in partition['train_families']:
 if family in covered:continue
 candidates=sorted((t for t in train if family in families(t)),key=lambda t:rank(t['id']))
 t=candidates[0];selected.add(t['id']);covered|=families(t);synt_count+=2*count(t)
assert covered==set(partition['train_families']) and synt_count<=320
for t in sorted(train,key=lambda t:rank(t['id'])):
 if t['id'] not in selected and synt_count+2*count(t)<=320:
  selected.add(t['id']);synt_count+=2*count(t)
tokenizer=AutoTokenizer.from_pretrained('models/hf-qwen3.5-4b',local_files_only=True);eos={tokenizer.eos_token_id}
train_catalog=tools_from_catalog('/Users/bao/Downloads/train+public_test','train');rows=[];sources={}
for sid in sorted(chosen_gold):
 rs=gold[sid];rows.extend(copy.deepcopy(rs));sources[sid]={'parent_id':sid,'group':'gold','input_mode':'gold','purpose':'train','decisions':len(rs),'ends_in_ask':not rs[-1]['terminal']}
for t in aug:
 rs=render_complete(t,train_catalog,tokenizer,eos)
 for r in rs:r['input_mode']='train_augmentation'
 rows.extend(rs);sources[t['id']]={'parent_id':t['parent_id'],'group':'gold','input_mode':'train_augmentation','purpose':'train','decisions':len(rs),'ends_in_ask':not rs[-1]['terminal']}
catalog=json.loads((b/'u2-scale1900-v192b-01/catalog.json').read_text());flat={t['name']:t for a in catalog['apps'] for t in a['tools']};rt=load_runtime(b/'fc44-input-01/zaic_tools')
for sid in sorted(selected):
 t=byid[sid];trajectory=verified_trajectory(t,outcomes[sid],catalog,lambda task:rt.Session(task['id'],copy.deepcopy(task['initial_state']),catalog));rs=render_complete(trajectory,flat,tokenizer,eos);assert len(rs)==count(t)
 rows.extend(rs);sources[sid]={'parent_id':sid,'group':'synthetic','input_mode':'verified_synthetic','purpose':'train','verified':True,'template_families':sorted(families(t)),'decisions':len(rs),'ends_in_ask':not rs[-1]['terminal']}
expected=gold_count+aug_count+synt_count;assert expected<=640
selection={'seed':'v193-R2-subset','gold_source_ids':sorted(chosen_gold),'b1_source_ids':[t['id'] for t in aug],'synthetic_parent_ids':sorted(selected),'expected_decisions_with_one_paraphrase_each':expected,'gold_decisions_including_b1':gold_count+aug_count,'synthetic_decisions_with_paraphrases':synt_count,'covered_families':sorted(covered),'heldout_families':partition['heldout_families'],'paraphrase_rule':'First lexical-and-semantically accepted variant in the one bounded attempt for this parent;do not replace parent from another family. If missing,record exclusion and fail coverage if a family disappears.','pins':{'gold_pairs':sha(gold_root/'pairs.jsonl'),'family_partition':sha(b/'u11-fam120-v193-01/family-partition.json'),'b1_accepted':sha(b/'b1-value20-v193-01/accepted-trajectories.jsonl')}}
(out/'selection.json').write_text(json.dumps(selection,indent=2)+'\n');(out/'base-native-pairs.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows));(out/'base-sources.json').write_text(json.dumps(sources,indent=2)+'\n')
report={'gold_parents':len(chosen_gold),'b1_variants':19,'synthetic_parents':len(selected),'train_families':len(covered),'heldout_family_overlap':0,'base_decisions_before_paraphrases':len(rows),'expected_total_decisions':expected,'expected_updates':math.ceil(expected/8),'base_tokens':sum(r['total_tokens'] for r in rows),'max_tokens':max(r['total_tokens'] for r in rows),'cross_app_synthetic_parents':sum(len(families(byid[sid]))>1 for sid in selected),'selection_sha256':sha(out/'selection.json'),'complete':False,'reason':'Paraphrase lexical checks and semantic audit pending;not a launchable training bundle'}
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
