import base64,copy,hashlib,json,re,unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path
root=Path('work/v2010-asr-noise'); out=root/'eligibility.json'
assert not out.exists()
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
norm=lambda t:' '.join(re.findall(r'\w+',unicodedata.normalize('NFC',t).lower()))
plan_path=Path('kaggle/jobs/v20-s3-seg01-r02/plan.local.json');plan=load(plan_path)
def dec(name):
 b=base64.b64decode(plan['files'][name]);assert hashlib.sha256(b).hexdigest()==plan['pins'][name];return b
cfg=json.loads(dec('bundle/config.json')); rows=[json.loads(l) for l in dec('bundle/messages.jsonl').splitlines()]
byid={r['id']:r for r in rows};excluded=set(cfg['excluded_ancestry'])
t1=load('outputs/handoff/v18/t1-plan.json');cache_path=Path('outputs/handoff/v18/t1-asr2-inputs-01/checkpoint.json');cache=load(cache_path)
assert cache['status']=='complete' and cache['provenance']['samples']==294
assert 'ASR2 checkpoint792' in cache['provenance']['decoding']
transcripts={r['audio']:r['text'] for r in cache['records']};assert len(transcripts)==731
raw_path=Path('/Users/bao/Downloads/train+public_test/train/train.jsonl')
raw={r['id']:r for r in (json.loads(l) for l in raw_path.read_text().splitlines())}
assert sha(raw_path)==load('outputs/splits.json')['dataset_sha256']
critical={'không','chưa','đừng','hủy','nếu','trừ','chỉ','thôi','trước','sau'}
counts=Counter();eligible=[];reviews={};rejections=[]
def atomic(v):
 if isinstance(v,dict):return [x for a in v.values() for x in atomic(a)]
 if isinstance(v,list):return [x for a in v for x in atomic(a)]
 return [v]
for sid in sorted(t1['asr_source_ids']):
 reason=None
 if sid in excluded or sid not in byid:reason='excluded_or_missing_clean_trajectory'
 if reason:counts[reason]+=1;rejections.append({'id':sid,'reason':reason});continue
 gold=byid[sid];assert not gold['function_masked'] and gold['parent_id']==sid and gold['kind']=='gold'
 sample=raw[sid];speech=[t for t in sample.get('history',[]) if t['role']=='user']+[sample]
 indices=[i for i,m in enumerate(gold['messages']) if m['role']=='user']
 assert len(speech)==len(indices)
 pairs=[];changed=copy.deepcopy(gold)
 values=[v for m in gold['messages'] for c in m.get('tool_calls',[]) for v in atomic(c['function']['arguments'])]
 for utterance,index in zip(speech,indices,strict=True):
  old=utterance['audio_text'];new=transcripts[utterance['audio']]
  message=gold['messages'][index]['content'];assert message.count(old)==1
  changed['messages'][index]['content']=message.replace(old,new,1)
  a,b=norm(old),norm(new)
  if a==b:continue
  pairs.append({'message_index':index,'gold':old,'asr':new})
  if re.findall(r'\d+',a)!=re.findall(r'\d+',b):reason='changed_digit_sequence'
  elif Counter(w for w in a.split() if w in critical)!=Counter(w for w in b.split() if w in critical):reason='changed_scope_or_negation_marker'
  else:
   for value in values:
    if isinstance(value,str) and len(norm(value))>=2 and norm(value) in a and norm(value) not in b:reason='lost_literal_argument';break
  if reason:break
 if not reason and not pairs:reason='no_material_word_change'
 if reason:counts[reason]+=1;rejections.append({'id':sid,'reason':reason});continue
 assert [m for m in gold['messages'] if m['role']!='user']==[m for m in changed['messages'] if m['role']!='user']
 assert gold['tools']==changed['tools'] and len(gold['messages'])==len(changed['messages'])
 eligible.append(sid);reviews[sid]={'id':sid,'changed_speech':pairs,'current_request':sample['audio_text'],'current_actions':sample['label']['tool_calls']}
ranked=sorted(eligible,key=lambda s:hashlib.sha256(('v2010-i21-select:'+s).encode()).digest())
selected=ranked[:64] if len(ranked)>=64 else []
audit=sorted(selected,key=lambda s:hashlib.sha256(('v2010-i21-audit:'+s).encode()).digest())[:20]
(root/'screened-rejections.json').write_text(json.dumps(rejections,ensure_ascii=False,indent=2)+'\n')
(root/'audit20.json').write_text(json.dumps([reviews[s] for s in audit],ensure_ascii=False,indent=2)+'\n')
report={'time':datetime.now().astimezone().isoformat(),'status':'AWAIT_MANUAL' if selected else 'FAIL_INSUFFICIENT_ELIGIBLE_SOURCES','asr2_sources':294,'asr2_clips':731,'excluded_ancestry':len(excluded),'eligible_sources':len(eligible),'screen_rejections':dict(counts),'selected_ids':selected,'audit_ids':audit,'parent_plan_sha256':sha(plan_path),'asr2_cache_sha256':sha(cache_path),'filter':'Fixed exact digits,critical-scope markers,and all utterance-contained literal tool-argument strings;at least one normalized word change. Semantic manual audit still mandatory.','heldout_overlap':len(set(selected)&excluded),'new_inference':0,'gpu_hours':0,'public_inputs_read':False}
out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in {'selected_ids','audit_ids'}},ensure_ascii=False))
