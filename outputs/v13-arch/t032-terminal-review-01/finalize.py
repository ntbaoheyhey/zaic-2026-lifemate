from pathlib import Path
import json,hashlib,datetime,os
P=Path;r=P('outputs/v13-arch/t032-terminal-review-01');now=datetime.datetime.now().astimezone().isoformat(timespec='seconds');cases=json.loads((r/'case-bundle.json').read_text());numerical=json.loads((r/'numerical-review.json').read_text());audit=[]
for c in cases:
 s=c['sealed_spec'];events=[t for t in c['trace']['trace'] if 'executed' in t];read=events[0]['result'];records=[v for seq in read.values() if isinstance(seq,list) for v in seq if isinstance(v,dict)];matches=[v for v in records if v.get('name')==s['selector']['name'] and (s['selector']['type'] is None or v.get('type')==s['selector']['type'])]
 assert len(matches)==1 and matches[0]==s['original']
 assert s['selector']['name'] in c['history'][0]['text']
 if c['app']=='household_chores':assert s['effect']['after'] in read['members'] and s['effect']['after'] in c['request']
 if c['score']==1:
  assert events[-1]['result']['item']==s['expected'] and c['prediction']['tool_calls']==[s['read'],s['write']]
  interpretation='Correct unique history selector, current requested action and observed target ID; exact write effect with other fields preserved.'
 else:
  assert c['id'] in {'train_0749','train_1297','train_0813'} and c['prediction']['tool_calls']==[s['read']]
  last=c['trace']['trace'][-1];assert last['model_output']=='' and last['generated_tokens']==1 and last['final_text'] and last['finish_reason']=='stop'
  interpretation='Premature completion after correct read. Unique named chore and requested member are present; required reassignment is omitted. No wrong-tool or wrong-argument proposal exists, so specific history-binding causality is unproven.'
 audit.append({'id':c['id'],'fixed20':c['fixed20'],'task_valid':True,'unique_selector_grounded':True,'actual_score':c['score'],'semantic_review':interpretation})
terminal=json.loads(P('outputs/v13-eng/t032-history-baseline-01/terminal.json').read_text());n=0
for attempt in terminal['attempts']:
 for name,sha in attempt['files_sha256'].items():assert hashlib.sha256((P(attempt['directory'])/name).read_bytes()).hexdigest()==sha;n+=1
assert n==200 and len(audit)==21 and sum(x['fixed20'] for x in audit)==20
(r/'semantic-audit.json').open('x').write(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
report={**numerical,'time':now,'attempt_file_pins_verified':n,'semantic_review_pending':False,'semantic_cases':21,'fixed20_reviewed':20,'non_full_reviewed':3,'invalid_tasks':0,'independently_verified_wrong_tool_or_argument_binding_errors':0,'premature_post_read_completion':3,'bootstrap_ci95':terminal['result']['diagnostic_ci95'],'decision':'DEPRIORITIZE single-immediate-antecedent synthetic expansion:47/50=94% fullsuccess exceeds preregistered90%. Only3nonfull in1app, all premature completion; zero wrongtool/argument proposals. No scale/student training or model gain.','limitations':['Synthetic TRAIN diagnostic only, not official development score.','T026 direct50/50 is a historical anchor; no randomized causal effect or model-quality gain.','No conclusion about long history, multiple competing referents, temporal reasoning or broader B2 capability.'],'preserved_reviewer_failures':['invocation-failure-01.json','invocation-failure-02.json']}
(r/'report.json').open('x').write(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['limitations']}))
