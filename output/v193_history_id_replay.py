import copy,hashlib,json
from pathlib import Path
from build_trajectories import replay
from lifemate.data import read_jsonl,load_runtime,tools_from_catalog
root=Path('/Users/bao/Downloads/train+public_test');out=Path('outputs/handoff/v19/b6-history20-v193-01');selected=json.loads((out/'selection.json').read_text())['sources'];allowed=set(json.loads(Path('outputs/handoff/v15/b-training-data-02/none/config.json').read_text())['allowed_sources']);raw={r['id']:r for r in read_jsonl(root/'train/train.jsonl')};rt=load_runtime(root,'train');catalog=tools_from_catalog(root,'train');summary=[];trajectories=[]
assert 'B6-history-ID20' in Path('outputs/handoff/v19/BOARD.md').read_text()
def transform(value,mapping):
 if isinstance(value,str):return mapping.get(value,value)
 if isinstance(value,list):return [transform(x,mapping) for x in value]
 if isinstance(value,dict):return {mapping.get(k,k):transform(v,mapping) for k,v in value.items()}
 return value
def save(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
save(out/'augmented-data/train/train_tools_catalog.json',json.loads((root/'train/train_tools_catalog.json').read_text()))
for spec in selected:
 sid=spec['id'];assert sid in allowed;row=raw[sid];state=json.loads((root/f'train/train_environment/{sid}/state.json').read_text());expected=copy.deepcopy(state);expected.update(copy.deepcopy(row['label']['final_state']))
 ids=sorted({x['value'] for x in spec['grounded_ids']});mapping={v:'history_'+hashlib.sha256((sid+':'+v).encode()).hexdigest()[:12] for v in ids};assert len(set(mapping.values()))==len(mapping)
 inverse={v:k for k,v in mapping.items()};augmented=transform(row,mapping);newstate=transform(state,mapping);newexpected=transform(expected,mapping);aid='b6v193-'+sid;augmented['id']=aid
 save(out/f'augmented-data/train/train_environment/{aid}/state.json',newstate)
 original_env=rt.ToolEnv('train',sid,root=root);original=replay(row,catalog,lambda _:original_env)
 env=rt.ToolEnv('train',aid,root=out/'augmented-data');trajectory=replay(augmented,catalog,lambda _:env)
 errors=sum(not s['result'].get('ok') or s['result'].get('done') is False for s in trajectory['steps']);calls_equal=transform(env.get_tool_calls(),inverse)==original_env.get_tool_calls();observations_equal=transform(trajectory['steps'],inverse)==original['steps'];hash_ok=env.get_state_hash()==rt.state_hash(newexpected)
 # Text and conversational intent are untouched. Only machine identifiers change.
 assert row['audio_text']==augmented['audio_text']
 assert [(h['role'],h.get('audio_text',h.get('text'))) for h in row['history']]==[(h['role'],h.get('audio_text',h.get('text'))) for h in augmented['history']]
 record={'id':aid,'parent_id':sid,'renamed_ids':mapping,'execution_errors':errors,'current_calls_inverse_match':calls_equal,'observations_inverse_match':observations_equal,'state_hash_match':hash_ok,'history_user_and_assistant_text_unchanged':True,'accepted':not errors and calls_equal and observations_equal and hash_ok};summary.append(record)
 if record['accepted']:trajectory['parent_id']=sid;trajectories.append(trajectory)
save(out/'augmentation-outcomes.json',summary)
save(out/'augmentation-report.json',{'attempted':20,'accepted':sum(r['accepted'] for r in summary),'history_grounding_review':20,'call_count':sum(len(t['steps']) for t in trajectories),'renamed_ids':sum(len(r['renamed_ids']) for r in summary),'heldout_overlap':0,'manual_new_semantics':'None;natural-language turns are byte-identical;only grounded machineIDs consistently renamed','training_exported':False,'r2_subset_changed':False,'model_quality_measured':False})
(out/'augmented-trajectories.jsonl').write_text(''.join(json.dumps(t,ensure_ascii=False)+'\n' for t in trajectories))
print((out/'augmentation-report.json').read_text())
print(json.dumps([r for r in summary if not r['accepted']]))
