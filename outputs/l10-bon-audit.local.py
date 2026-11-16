from pathlib import Path
import json, hashlib, statistics
from lifemate.data import select_rows
from l10_train_bon import summarize
p=Path('outputs/l10-train-bon12-01.jsonl'); records=[json.loads(s) for s in p.read_text().splitlines()]
plan=json.loads(Path('outputs/l10-bon-plan-01.json').read_text()); ids=plan['ids']
assert len(records)==60 and [(r['id'],r['trial']) for r in records]==[(i,t) for i in ids for t in range(5)]
assert hashlib.sha256(Path('outputs/splits.json').read_bytes()).hexdigest()==plan['manifest_sha256']
rows={r['id']:r for r in select_rows(Path('data'),'train','outputs/splits.json','train')}
assert set(ids)<=rows.keys()
for record in records:
 for turn in record['trace']['fewshot']['turns']:
  assert 'source_ids' in turn and record['id'] not in turn['source_ids']
  assert set(turn['source_ids'])<=rows.keys()
metric=json.loads(p.with_suffix('.metrics.json').read_text()); summary=summarize(records,ids,4)
for key in ['greedy','sample1','oracle_sample_n','oracle_greedy_plus_n','oracle_gain_over_greedy']:assert abs(metric[key]-summary[key])<1e-10
result={'kind':'prespecified stratified train pilot, not population estimate','n_inputs':12,'n_rollouts':60,'source_id_exclusion_checked':True,'bank_ids_train_only_checked':True,'groups':{},'timeouts':sum(r['metrics']['timed_out'] for r in records),'execution_errors':sum(r['metrics']['execution_error'] for r in records),'invalid_hashes':sum(not r['metrics']['hash_valid'] for r in records),'summary_source':str(p.with_suffix('.metrics.json')),'mean_rollout_s':statistics.mean(r['trace']['elapsed_seconds'] for r in records),'caveat':'Model never receives scorer/labels; oracle selection is train-only; N4 and 12purposively stratified inputs cannot estimate heldout SFT gain.'}
for kind in ['empty','ask','action']:
 selected=[i for i in ids if ('empty' if not rows[i]['label']['tool_calls'] else 'ask' if any(c['name']=='sys.ask_missing_info' for c in rows[i]['label']['tool_calls']) else 'action')==kind]
 ss=summarize([r for r in records if r['id'] in selected],selected,4)
 full=lambda subset:sum(x['oracle_greedy_plus_n']>=1-1e-9 for x in subset)
 ss['n_full_success_greedy']=sum(x['greedy']>=1-1e-9 for x in ss['details']); ss['n_full_success_oracle']=full(ss['details']); ss['n_improved_oracle']=sum(x['oracle_greedy_plus_n']>x['greedy']+1e-9 for x in ss['details']);result['groups'][kind]=ss
out=Path('outputs/l10-bon-audit-01.json'); assert not out.exists();out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='groups'}))
for k,v in result['groups'].items():print(k,{n:v[n] for n in ['samples','greedy','sample1','oracle_sample_n','oracle_greedy_plus_n','oracle_gain_over_greedy','n_full_success_greedy','n_full_success_oracle','n_improved_oracle']})
