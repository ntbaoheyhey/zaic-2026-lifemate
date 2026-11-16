import collections,datetime,json,statistics
from pathlib import Path
root=Path('outputs/kaggle/v20-f2-b-01/collected/epoch-004/evaluation')
report={'time':datetime.datetime.now().astimezone().isoformat(),'source':'F2 epoch4 existing train100 traces','decision':'Whether sample-local cache deserves a paired quality pilot; no held-out tuning.'}
rows=[json.loads(x) for x in (root/'train100.traces.jsonl').read_text().splitlines()]
prefill=decode=repeated=elapsed=0.; generations=cached=multi=0; counter=collections.Counter();samples=[]
for row in rows:
 steps={}
 for event in row['trace']:
  if isinstance(event.get('prefill_seconds'),(int,float)):
   steps.setdefault(event['step'],{k:event.get(k) for k in ['prefill_seconds','generate_seconds','generated_tokens','prompt_tokens','cached_prompt_tokens']})
 gs=list(steps.values());terminal=row.get('terminal_generation') or {}
 if isinstance(terminal.get('prefill_seconds'),(int,float)) and not any(all(g.get(k)==terminal.get(k) for k in ['prefill_seconds','generate_seconds','generated_tokens']) for g in gs):
  gs.append(terminal)
 ps=sum(g['prefill_seconds'] for g in gs)
 ds=sum(g.get('generate_seconds',0) or 0 for g in gs)
 rs=sum(g['prefill_seconds'] for g in gs[1:])
 prefill+=ps;decode+=ds;repeated+=rs;elapsed+=row['elapsed_seconds'];generations+=len(gs);multi+=len(gs)>1
 cached+=sum(bool(g.get('cached_prompt_tokens')) for g in gs)
 counter[row['stop_reason']]+=1
 samples.append({'elapsed_seconds':row['elapsed_seconds'],'prefill_seconds':ps,'repeated_prefill_seconds':rs,'generations':len(gs),'timed_out':row['timed_out']})
report.update(sources=len(rows),timeouts=sum(r['timed_out'] for r in rows),execution_errors=sum(bool(r['execution_error']) for r in rows),observed_generations=generations,cached_generations=cached,multi_generation_samples=multi,prefill_seconds=prefill,decode_seconds=decode,total_sample_seconds=elapsed,repeated_prefill_seconds=repeated,prefill_share_of_elapsed=prefill/elapsed,repeated_prefill_share_of_elapsed=repeated/elapsed,median_sample_seconds=statistics.median(r['elapsed_seconds'] for r in rows),stop_reasons=counter,limits=['Timing excludes unrecorded work after hard timeout.','Repeated prefill is only an upper bound on removable work; new suffixes still require processing.','Numerical parity, peak memory and full-size quality remain unmeasured.'])
Path('work/v208-prefill/analysis.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
