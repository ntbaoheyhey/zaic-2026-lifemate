import collections, hashlib, json, sys
from pathlib import Path
sys.path[:0] = ['src', 'scripts']
from autopilot_state import atomic_write, locked, now
from lifemate.data import read_jsonl, tools_from_catalog
from lifemate.native_agent import parse_native_plan

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def finding(claim, evidence, status='confirmed'):
    path=Path('research/lifemate/P-FINDINGS.jsonl')
    with locked(path):
        rows=[json.loads(x) for x in path.read_text().splitlines()]
        ident='P11-'+str(max(int(x['id'].split('-')[1]) for x in rows)+1).zfill(3)
        with path.open('a') as f:
            f.write(json.dumps(dict(id=ident,time=now(),claim=claim,evidence=evidence,status=status),ensure_ascii=False)+'\n')
    return ident

out=Path('outputs/v11-p/status-P-R-20261105-1212.json');assert not out.exists()
supervisor=json.loads(Path('outputs/v11-p/v11-p-main-anchor-gold152-01-supervisor/run.json').read_text())
status={'time':now(),'P':{'job':supervisor['job'],'status':supervisor['status'],'completed_rows':sum(1 for _ in Path('outputs/v11-p/v11-p-main-anchor-gold152-01.jsonl').open()),'next':'terminal152 score then yield R7; audio only if gold delta>=1'},'R':{'state_source':'.worktrees/train/research/lifemate/R-NOW.md','state_sha256':sha('.worktrees/train/research/lifemate/R-NOW.md'),'full64_new_correct':[41,256],'current':'Preparing private Kaggle expansion for911train sources; R7 requested after anchor','R5_started':False},'gates':{'R5_prerequisites':['curated replay-verified training data','R7 backward feasibility and compute budget','frozen inference prompt'],'R5_keep':'heldout150 agent paired CI95 lower bound>0','full_train':'Exact train full user instruction required by codex-v11-R.md','P3_mac':'gold delta>=1 then audio delta>0, CIlo>-0.5, falseempty increase<=2','BEST':'Kaggle delta>=2, no timeout increase, correctempty decrease<=2'},'submission':{'existing':'mainE5 public634 validatePASS, observed public26.44','next':'Only after new candidate passes Kaggle keep gates; no reliable completion ETA'}}
atomic_write(out,status)
finding('User status rechecked: Panchor still running; R confirmed full64 data gate16.016% and prepares911-source Kaggle expansion. R5 not started, needs curated data/R7/frozen prompt; keep only heldout150 CIlo>0. Existing634mainE5 submission validated, public26.44 already recorded. New submission waits Kaggle retention; fulltrain remains exact-command gated.',str(out))

report={'time':now(),'scope':'Research22 parser-boundary completion; recorded mainE5 gold/audio only, no model or ToolEnv execution','source_sha256':sha('src/lifemate/native_agent.py'),'results':{}}
assert report['source_sha256']=='76127d600179f8be51ac80a13f0ff55d4f3fffc8af1bea03ad12441ca00060d4'
catalog=tools_from_catalog(Path('../../../Downloads/train+public_test'),'train')
for mode in ['gold','audio']:
    path=Path(f'outputs/v10-d/main-{mode}152-01.traces.jsonl')
    counts=collections.Counter();failures=[];suspect=[]
    for trace in read_jsonl(path):
        events={}
        for event in trace['trace']:
            if 'model_output' in event:
                key=event['step']
                if key in events:assert events[key]['model_output']==event['model_output']
                else:events[key]=event
        for step,event in sorted(events.items()):
            counts['generation_outputs']+=1
            value=event['model_output']
            try:
                actions,_=parse_native_plan(value,catalog)
                counts['parsed_proposals']+=len(actions)
                if not actions:
                    counts['empty_text' if not value.strip() else 'nonempty_noncall']+=1
                    if any(tag in value for tag in ['<function=','<parameter=','</tool_call>','<tool_response>']):suspect.append({'id':trace['id'],'step':step,'output_sha256':hashlib.sha256(value.encode()).hexdigest()})
                else:counts['call_generations']+=1
            except (ValueError,TypeError) as exc:
                counts['parser_errors']+=1
                assert event.get('validation_error')==str(exc)
                later=[e for s,e in sorted(events.items()) if s>step]
                failures.append({'id':trace['id'],'step':step,'error':str(exc),'output_sha256':hashlib.sha256(value.encode()).hexdigest(),'generation_metadata':{k:v for k,v in event.items() if any(x in k for x in ['token','finish','trunc'])},'later_executed_tools':[e['executed']['name'] for e in later if e.get('executed')],'terminal_stop':trace['stop_reason']})
    report['results'][mode]={'counts':dict(counts),'parser_failures':failures,'suspect_no_opening_tag':suspect,'input_sha256':sha(path)}
assert sum(r['counts'].get('parser_errors',0) for r in report['results'].values())==1
assert not any(r['suspect_no_opening_tag'] for r in report['results'].values())
report['limitations']=['Descriptive record audit; no rule, parser, prompt or gate changed.','Parser retry succeeds structurally; this is not evidence that recovered arguments or final state are correct.']
report['script_sha256']=sha(__file__)
p=Path('outputs/v11-p/research22-parser-boundary-01.json');assert not p.exists();atomic_write(p,report)
ident=finding('Research22 parser boundary verified across912generated outputs: one audio Unclosed native parameter error exactly matches recorded controller rejection, followed by an executed email.create_draft retry. No no-call output hides native function/parameter markers without an opening tool_call. Frozen repair support conclusion unchanged; structural recovery is not semantic correctness.',str(p))
path=Path('research/lifemate/P-NOW.md');s=path.read_text();s=s.replace('Audit22:repair chạm1gold/2audio;trầnđiềukiện0,658/0,877đ;P4livegiữlịch;P11-088.',f'Audit22:repair1gold/2audio;1parseerror audio đãretry;P4livegiữlịch;{ident}.')
assert len(s.splitlines())<=30
path.write_text(s)
print(json.dumps({'status':str(out),'parser_audit':str(p),'finding':ident,'counts':{k:v['counts'] for k,v in report['results'].items()}}))
