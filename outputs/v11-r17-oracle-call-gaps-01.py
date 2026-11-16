"""Read-only CPU taxonomy of completed hinted trajectories; no gate or prompt changes."""
import argparse,collections,json
from pathlib import Path
from lifemate.data import read_jsonl,tools_from_catalog
from lifemate.run_io import atomic_json,timestamp
from r11_audit_rationalization import read_rollouts
from r11_rationalize import digest,summarize

p=argparse.ArgumentParser()
p.add_argument('--sources',type=Path,nargs='+',required=True)
p.add_argument('--output',type=Path,required=True)
a=p.parse_args()
assert not a.output.exists() and not a.output.is_absolute()
planpath=Path('outputs/v11-r3-pilot-plan-01.json')
plan=json.loads(planpath.read_text())
data=Path('data/train/train.jsonl')
assert digest(data)==plan['dataset_sha256']
raw={r['id']:r for r in read_jsonl(data) if r['id'] in plan['ids']}
catalog=tools_from_catalog(Path('data'),'train')
totals=collections.Counter();missing_tools=collections.Counter();extra_tools=collections.Counter();outside_tools=collections.Counter();stops=collections.Counter()
details=[];seen=set();shas={str(p):digest(p) for p in [Path(__file__),planpath,Path('src/lifemate/native_agent.py')]}
for source in a.sources:
 reportpath=source/'report.json';path=source/'rollouts.jsonl'
 report=json.loads(reportpath.read_text())
 assert digest(path)==report['files_sha256'][str(path)]
 records=read_rollouts(path);ids=sorted({r['id'] for r in records})
 assert not seen.intersection(ids)
 seen.update(ids)
 measured=summarize(records,ids)
 assert all(report.get(k)==v for k,v in measured.items())
 shas.update({str(p):digest(p) for p in [reportpath,path]})
 for r in records:
  if not r['trial']:continue
  totals['hinted_rollouts']+=1
  expected=collections.Counter(c['name'] for c in raw[r['id']]['label']['tool_calls'])
  actual=collections.Counter(c['name'] for c in r['prediction']['tool_calls'])
  missing,extra=expected-actual,actual-expected
  outsiders={n:c for n,c in actual.items() if n not in set(expected)|{'sys.ask_missing_info'}}
  if not missing and not extra:
   totals['same_multiset']+=1
   continue
  totals['multiset_mismatch']+=1
  bucket='missing_and_extra' if missing and extra else 'missing_only' if missing else 'extra_only'
  totals[bucket]+=1
  totals['has_missing_write']+=any(catalog[n].get('kind')=='write' for n in missing)
  totals['has_missing_read']+=any(catalog[n].get('kind')=='read' for n in missing)
  totals['has_extra_read']+=any(catalog[n].get('kind')=='read' for n in extra)
  totals['has_extra_meta']+=any(catalog[n].get('kind')=='meta' for n in extra)
  totals['has_outside_hint_calls']+=bool(outsiders)
  totals['extra_count_of_expected_name']+=any(n in expected for n in extra)
  totals['false_empty']+=bool(expected and not actual)
  missing_tools.update(missing);extra_tools.update(extra);outside_tools.update(outsiders)
  stops[r['metrics']['stop_reason']]+=1
  details.append({'id':r['id'],'trial':r['trial'],'bucket':bucket,'missing':dict(missing),'extra':dict(extra),'outside_hint':outsiders,'stop_reason':r['metrics']['stop_reason']})
out={'time':timestamp(),'sources':len(seen),'totals':dict(totals),'missing_tools':dict(missing_tools),'extra_tools':dict(extra_tools),'outside_hint_tools':dict(outside_tools),'stop_reasons':dict(stops),'details':details,'input_sha256':shas,'scope':'Completed train sources only;overlapping has_* features,not causal attribution or independent192samples. Schema filtering does not replace runtime installed-tool allowlist. No new arm,threshold,generation or expansion decision.'}
atomic_json(a.output,out)
print(json.dumps({k:out[k] for k in ['sources','totals','outside_hint_tools','stop_reasons']}))
