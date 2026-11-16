import copy,datetime,hashlib,json,re,tempfile
from pathlib import Path
from build_trajectories import replay
from lifemate.data import load_runtime,read_jsonl,tools_from_catalog
from v15_coverage import eligible_ids
repo=Path.cwd();root=Path('/Users/bao/Downloads/train+public_test');out=repo/'outputs/handoff/v19/b1-value20-v193-01';out.mkdir(exist_ok=False)
sel=json.loads((repo/'outputs/handoff/v19/b1-augmentation-selection-v192b.json').read_text())['sources']
allowed=set(eligible_ids(json.loads((repo/'outputs/splits.json').read_text()),json.loads((repo/'outputs/v8-r-agent-heldout-150-01/manifest.json').read_text())['ids']))
raw={r['id']:r for r in read_jsonl(root/'train/train.jsonl')};catalog=tools_from_catalog(root,'train');rt=load_runtime(root,'train')
replacements=[('gọi lại cho khách','kiểm tra hộp thư'),('thợ sửa mái','thợ sửa cửa sổ'),('Thu','Ngọc'),('mang laptop','mang sổ tay'),('Cấu hình buổi đọc','Thiết lập góc đọc'),('đi bộ','đi bộ thong thả'),('tiền vé bóng đá','tiền mua sách'),('An ninh buổi sáng','Theo dõi cửa sổ'),('18 phố Trúc Bạch','36 phố Bạch Mai'),('gọi lại cho khách','kiểm tra lịch tuần tới'),('gọi lại cho khách','chuẩn bị tài liệu họp'),('bến xe về quê','bến xe cuối tuần'),('Bàn giao vật liệu tái chế','Chuyển giao vật liệu tái chế'),('ra tiệm lấy bánh sale','ra tiệm lấy bánh đặt trước'),('tắt bếp','kiểm tra cửa sổ'),('Thành','Minh'),('lớp tiếng Anh cái Bông','lớp ngoại ngữ của Bông'),('Thành','Hải'),('đổ xăng','mua nước'),('Tin cần đọc','Bài báo nên xem')]
records=[];trajectories=[]
def save(path,value):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
for selection,(old,new) in zip(sel,replacements,strict=True):
 sid=selection['id'];assert sid in allowed
 row=copy.deepcopy(raw[sid]);assert old in row['audio_text'] and old!=new and new not in row['audio_text']
 pattern=re.compile(r'(?<!\w)'+re.escape(old)+r'(?!\w)')
 def replace(v):
  if isinstance(v,str):return pattern.sub(new,v)
  if isinstance(v,list):return [replace(x) for x in v]
  if isinstance(v,dict):return {k:replace(x) for k,x in v.items()}
  return v
 state=json.loads((root/f'train/train_environment/{sid}/state.json').read_text());expected=copy.deepcopy(state);expected.update(copy.deepcopy(row['label']['final_state']))
 augmented=replace(row);state=replace(state);expected=replace(expected)
 aid='b1v193-'+sid;augmented['id']=aid
 # The copy contains only transformed train data; no heldout source or public field.
 save(out/f'data/train/train_environment/{aid}/state.json',state)
 save(out/'data/train/train_tools_catalog.json',json.loads((root/'train/train_tools_catalog.json').read_text()))
 env=rt.ToolEnv('train',aid,root=out/'data')
 trajectory=replay(augmented,catalog,lambda _:env)
 errors=[i for i,s in enumerate(trajectory['steps']) if not s['result'].get('ok') or s['result'].get('done') is False]
 passed=not errors and env.get_state_hash()==rt.state_hash(expected)
 rec={'id':aid,'parent_id':sid,'replacement':{'from':old,'to':new},'request_before':row['audio_text'],'request_after':augmented['audio_text'],'actual_calls':env.get_tool_calls(),'errors':errors,'state_match':env.get_state_hash()==rt.state_hash(expected),'accepted':passed,'history_turns':len(row.get('history',[]))}
 records.append(rec)
 if passed:
  trajectory['parent_id']=sid;trajectories.append(trajectory)
 save(out/'outcomes.json',records)
(out/'trajectories.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in trajectories))
report={'created_at':datetime.datetime.now().astimezone().isoformat(),'attempted':20,'accepted':len(trajectories),'all_expected_state_hashes_match':all(r['state_match'] for r in records),'heldout_parent_overlap':0,'manual_audit_pending':True,'rule':'All20must execute,whole-failure exclusion;20manual naturalness/intent audits>=18;not a model gate','selection_sha256':hashlib.sha256((repo/'outputs/handoff/v19/b1-augmentation-selection-v192b.json').read_bytes()).hexdigest()}
save(out/'report.json',report);print(json.dumps(report))
for r in records:print(json.dumps({k:r[k] for k in ['id','request_after','errors','state_match','history_turns']},ensure_ascii=False))
