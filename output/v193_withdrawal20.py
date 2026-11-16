"""CPU-only paired withdrawal augmentation; never changes the frozen R2 corpus."""
import copy
import datetime
import hashlib
import json
from pathlib import Path

from build_trajectories import replay
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog

repo = Path.cwd()
root = Path('/Users/bao/Downloads/train+public_test')
out = repo/'outputs/handoff/v19/b8-withdrawal20-v193-01'
out.mkdir(exist_ok=False)
config_path = repo/'outputs/handoff/v15/b-training-data-02/none/config.json'
cfg = json.loads(config_path.read_text())
allowed, heldout = set(cfg['allowed_sources']), set(cfg['heldout_sources'])
assert not allowed & heldout
sources = [r for r in read_jsonl(root/'train/train.jsonl') if r['id'] in allowed and r['label']['tool_calls'] and all(c['name'] != 'sys.ask_missing_info' for c in r['label']['tool_calls'])]
chosen = sorted(sources, key=lambda r: hashlib.sha256(('v193-b8-withdrawal20:'+r['id']).encode()).hexdigest())[:20]
suffixes = [
    'Khoan đã, thôi không làm những việc vừa nói nữa nhé.',
    'À thôi, bỏ yêu cầu vừa rồi đi, tôi sẽ tự xử lý.',
    'Nhưng nghĩ lại thì thôi, chưa cần làm gì cả nhé.',
    'Đợi đã, đừng thực hiện yêu cầu vừa rồi nữa.',
    'Thôi khỏi làm những việc đó, để lúc khác tôi nhờ lại.',
]
selection = {'seed': 'v193-b8-withdrawal20', 'eligible_sources': len(sources), 'selected': [r['id'] for r in chosen], 'suffixes': suffixes, 'config_sha256': hashlib.sha256(config_path.read_bytes()).hexdigest(), 'heldout_overlap': 0, 'r2_changed': False}
(out/'selection.json').write_text(json.dumps(selection,ensure_ascii=False,indent=2)+'\n')
runtime = load_runtime(root,'train')
catalog = tools_from_catalog(root,'train')
outcomes, review, retained = [], [], []
for index, source in enumerate(chosen):
    sid=source['id']
    state=json.loads((root/f'train/train_environment/{sid}/state.json').read_text())
    expected=copy.deepcopy(state)
    expected.update(copy.deepcopy(source['label']['final_state']))
    original_env=runtime.ToolEnv('train',sid,root=root)
    original=replay(source,catalog,lambda _:original_env)
    variant=copy.deepcopy(source)
    # Reference supervision is local-only; no state enters trajectory.item.
    variant['audio_text']=source['audio_text'].rstrip()+' '+suffixes[index%len(suffixes)]
    variant['label']={'tool_calls': [], 'final_state': {}}
    withdrawn_env=runtime.ToolEnv('train',sid,root=root)
    withdrawn=replay(variant,catalog,lambda _:withdrawn_env)
    withdrawn['id']=sid+'-withdrawn'
    withdrawn['item']['id']=withdrawn['id']
    for kind,env,trajectory,expected_hash in [
        ('original',original_env,original,runtime.state_hash(expected)),
        ('withdrawn',withdrawn_env,withdrawn,runtime.state_hash(state)),
    ]:
        expected_calls=source['label']['tool_calls'] if kind=='original' else []
        outcomes.append({'id':sid,'variant':kind,'actual_calls_match':env.get_tool_calls()==expected_calls,'final_hash_match':env.get_state_hash()==expected_hash,'execution_errors':sum(not s['result'].get('ok') or s['result'].get('done') is False for s in trajectory['steps']), 'current_calls':len(env.get_tool_calls())})
    review.append({'id':sid,'original_request':source['audio_text'],'withdrawn_request':variant['audio_text'],'history_unchanged':withdrawn['item']['history']==original['item']['history'],'context_unchanged':withdrawn['item']['context']==original['item']['context'],'original_calls':source['label']['tool_calls'],'withdrawn_calls':[]})
    retained.extend([original,withdrawn])
for name,data in [('outcomes.json',outcomes),('manual-review-input.json',review)]:
    (out/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
(out/'candidate-trajectories.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in retained))
report={'time':datetime.datetime.now().astimezone().isoformat(),'eligible_sources':len(sources),'selected_parents':len(chosen),'variants':len(outcomes),'replay_pass':sum(o['actual_calls_match'] and o['final_hash_match'] and not o['execution_errors'] for o in outcomes),'manual_review_pending':True,'heldout_overlap':0,'r2_changed':False,'model_run':False,'new_public_catalog_tasks':0,'training_exported':False}
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
for r in review:
    print(json.dumps({'id':r['id'],'request':r['withdrawn_request'],'gold_names':[c['name'] for c in r['original_calls']]},ensure_ascii=False))
