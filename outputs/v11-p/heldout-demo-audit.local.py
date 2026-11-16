import collections,hashlib,json,sys,time
from pathlib import Path
from types import SimpleNamespace
sys.path[:0]=['src','scripts']
from transformers import AutoTokenizer
from diagnose_v10 import selected
from l10_dynamic_fewshot import DynamicBank
from p11_fewshot_policy import PolicyBank,PolicyBackend
from lifemate.data import make_input,tools_from_catalog
from lifemate.native_agent import build_messages
from lifemate.fewshot import FewShotBank,FewShotBackend
from lifemate.run_io import atomic_json

root=Path('../../../Downloads/train+public_test')
bank_path='outputs/e5-fewshot-bank-v4-02'
rows=selected(root,'train-heldout')
catalog=tools_from_catalog(root,'train')
tokenizer=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True)
stub=SimpleNamespace(tokenizer=tokenizer,context_limit=16384,complete=lambda *a,**k:None)
arms={'E5':FewShotBank(bank_path),'BM25':DynamicBank(bank_path),'quota':PolicyBank(bank_path,policy='quota',calibration='outputs/v11-p/quota-calibration-01.policy.json'),'anchor':PolicyBank(bank_path,policy='anchor')}
assert all(not {r['id'] for r in rows}&{e['id'] for e in b.examples} for b in arms.values())
stats={a:collections.Counter() for a in arms};details=[]
for row in rows:
    item=make_input(row,'train')
    allowed={n for app in item['context']['installed_apps'].values() for n in app['tools']}|{'sys.ask_missing_info'}
    tools=[{'type':'function','function':{k:catalog[n][k] for k in ('name','description','parameters','returns') if k in catalog[n]}} for n in sorted(allowed) if n in catalog]
    messages=build_messages(item)
    wanted={c['name'] for c in row['label']['tool_calls']}
    for arm,bank in arms.items():
        backend=(PolicyBackend if arm in {'quota','anchor'} else FewShotBackend)(stub,bank,item,source_id=row['id'],token_budget=2048)
        backend.complete(messages,256,time.monotonic()+60,tools)
        ids=backend.turns[-1]['source_ids']
        demos=[e for e in bank.examples if e['id'] in ids]
        names={n for e in demos for n in e['tool_names']}
        empty=sum(not e['actual_calls'] for e in demos)
        st=stats[arm];st['samples']+=1;st['demos']+=len(demos);st['empty_demos']+=empty
        st['no_demos']+=not demos;st['more_than_one_empty']+=empty>1
        st['wanted_names']+=len(wanted);st['covered_names']+=len(wanted&names)
        st['action_samples']+=bool(wanted);st['action_any_name_covered']+=bool(wanted&names)
        st['action_all_names_covered']+=bool(wanted) and wanted<=names
        details.append({'id':row['id'],'arm':arm,'selected_ids':ids,'empty_demos':empty,'wanted_names':len(wanted),'covered_names':len(wanted&names),'additional_tokens':backend.turns[-1]['additional_tokens']})
result={'partition':'train-heldout','samples':150,'model_loaded':False,'ToolEnv_created':False,'inference_performed':False,'tokenizer':'models/v10-d-main-4bit','budget':2048,'arms':{a:{**s,'name_micro_recall':s['covered_names']/s['wanted_names']} for a,s in stats.items()},'limitation':'Descriptive demo selection and gold name coverage only; not agent accuracy or evidence of stopping causality. No policy or threshold selected.','details':details}
atomic_json('outputs/v11-p/heldout-demo-audit-01.json',result)
print(json.dumps(result['arms']))
