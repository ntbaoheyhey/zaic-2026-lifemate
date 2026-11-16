import collections,hashlib,json,statistics,sys,time
from pathlib import Path
from types import SimpleNamespace
sys.path[:0]=['src','scripts']
from transformers import AutoTokenizer
from l10_dynamic_fewshot import DynamicBank
from p11_fewshot_policy import PolicyBank,PolicyBackend
from lifemate.data import make_input,tools_from_catalog,read_jsonl,select_rows
from lifemate.native_agent import build_messages
from lifemate.fewshot import FewShotBank,FewShotBackend
from lifemate.run_io import atomic_json

out=Path('outputs/v11-p/retrieval-asr-stability-01.json')
assert not out.exists()
root=Path('../../../Downloads/train+public_test')
rows=select_rows(root,'train','outputs/dev-ab.json','dev-A')
catalog=tools_from_catalog(root,'train')
paths={'E5_gold':'outputs/v10-d/main-gold152-01.traces.jsonl','E5_audio':'outputs/v10-d/main-audio152-01.traces.jsonl','BM25_gold':'outputs/v11-p/v11-p-main-bm25-gold152-01.traces.jsonl'}
traces={k:{r['id']:r for r in read_jsonl(p)} for k,p in paths.items()}
assert all(set(t)=={r['id'] for r in rows} for t in traces.values())
tokenizer=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True)
stub=SimpleNamespace(tokenizer=tokenizer,context_limit=16384,complete=lambda *a,**k:None)
bank_path='outputs/e5-fewshot-bank-v4-02'
arms={'E5':FewShotBank(bank_path),'BM25':DynamicBank(bank_path),'quota':PolicyBank(bank_path,policy='quota',calibration='outputs/v11-p/quota-calibration-01.policy.json'),'anchor':PolicyBank(bank_path,policy='anchor')}
assert not {r['id'] for r in rows}&{r['id'] for r in arms['E5'].examples}
stats={a:collections.Counter() for a in arms};details=[];verified=collections.Counter()
for index,row in enumerate(rows,1):
    tid=row['id']
    transcripts={x['audio']:x['text'] for x in traces['E5_audio'][tid]['asr_segments']}
    items={'gold':make_input(row,'train'),'audio':make_input(row,'train',transcripts)}
    wanted={c['name'] for c in row['label']['tool_calls']}
    allowed={n for app in items['gold']['context']['installed_apps'].values() for n in app['tools']}|{'sys.ask_missing_info'}
    tools=[{'type':'function','function':{k:catalog[n][k] for k in ('name','description','parameters','returns') if k in catalog[n]}} for n in sorted(allowed) if n in catalog]
    for arm,bank in arms.items():
        choices={}
        for mode,item in items.items():
            backend=(PolicyBackend if arm in {'quota','anchor'} else FewShotBackend)(stub,bank,item,source_id=tid,token_budget=2048)
            backend.complete(build_messages(item),256,time.monotonic()+60,tools)
            ids=backend.turns[0]['source_ids']
            demos=[e for e in bank.examples if e['id'] in ids]
            names={n for e in demos for n in e['tool_names']}
            choices[mode]={'ids':ids,'covered':len(names&wanted),'empty':sum(not e['actual_calls'] for e in demos),'tokens':backend.turns[0]['additional_tokens']}
            key=arm+'_'+mode
            if key in traces:
                recorded=traces[key][tid]['fewshot']['turns'][0]
                assert ids==recorded['source_ids'],(tid,key,ids,recorded)
                assert backend.turns[0]['additional_tokens']==recorded['additional_tokens']
                verified[key]+=1
        a,b=choices['gold'],choices['audio'];st=stats[arm];st['samples']+=1
        st['ordered_changed']+=a['ids']!=b['ids'];st['set_changed']+=set(a['ids'])!=set(b['ids'])
        st['top1_changed']+=a['ids'][:1]!=b['ids'][:1]
        st['overlap_demos']+=len(set(a['ids'])&set(b['ids']));st['gold_demos']+=len(a['ids'])
        st['wanted_tools']+=len(wanted);st['gold_covered']+=a['covered'];st['audio_covered']+=b['covered']
        st['coverage_lower_samples']+=a['covered']>b['covered'];st['coverage_higher_samples']+=a['covered']<b['covered']
        st['gold_empty_demos']+=a['empty'];st['audio_empty_demos']+=b['empty']
        details.append({'id':tid,'arm':arm,'gold':a,'audio':b,'wanted_tools':len(wanted)})
    if index%25==0:print(index,flush=True)
result={'question':'How does recorded ASR change exact token-budgeted BM25 examples versus gold?','samples':len(rows),'partition':'dev-A','model_loaded':False,'ToolEnv_created':False,'inference_performed':False,'recorded_first_turn_reproduced':dict(verified),'source_sha256':{p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in paths.values()},'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'arms':{a:{**s,'gold_tool_coverage':s['gold_covered']/s['wanted_tools'],'audio_tool_coverage':s['audio_covered']/s['wanted_tools']} for a,s in stats.items()},'details':details,'limitation':'CPU descriptive selection only using prior control ASR, not candidate ASR or agent accuracy. No new thresholds, no tuning, no causal attribution of gold/audio score difference. Frozen P2 plan unchanged.'}
atomic_json(out,result);print(json.dumps({k:v for k,v in result.items() if k not in ['details','source_sha256']},ensure_ascii=False))
