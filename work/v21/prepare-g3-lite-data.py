import collections,datetime,hashlib,json
from pathlib import Path
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
root=Path('outputs/handoff/v20');out=root/'v21-g3-lite-data-01';assert not out.exists()
parents=['g3-candidate-04','g2-accepted-assembly-04','g3-gold-01'];source={}
for name in parents:
 manifest=json.loads((root/name/'manifest.json').read_text());assert sha(root/name/'messages.jsonl')==manifest['messages_sha256']
 source[name]={'manifest_sha256':sha(root/name/'manifest.json'),'messages_sha256':manifest['messages_sha256']}
required={}
for name in parents[1:]:
 for line in (root/name/'messages.jsonl').read_bytes().splitlines(keepends=True):
  row=json.loads(line);assert row['id'] not in required;required[row['id']]=row['kind']
assert len(required)==6941
selected=[];ids=[];counts=collections.Counter();masked=0
for line in (root/'g3-candidate-04/messages.jsonl').read_bytes().splitlines(keepends=True):
 row=json.loads(line)
 if row['id'] not in required:
  assert row['kind'] in ('B1','B6');continue
 assert row['kind']==required[row['id']]
 selected.append(line);ids.append(row['id']);counts[row['kind']]+=1;masked+=bool(row.get('function_masked'))
assert len(ids)==len(set(ids))==6941 and set(ids)==set(required)
length_lines=[];tokens=0;supervised=0
for line in (root/'g3-candidate-04/G0-B-lengths.jsonl').read_bytes().splitlines(keepends=True):
 row=json.loads(line)
 if row['id'] in required:length_lines.append(line);tokens+=row['tokens'];supervised+=row['supervised']
assert len(length_lines)==6941
out.mkdir()
(out/'messages.jsonl').write_bytes(b''.join(selected));(out/'G0-B-lengths.jsonl').write_bytes(b''.join(length_lines))
report={'time':datetime.datetime.now().astimezone().isoformat(),'stage':'v21 conditional G3-lite data; not training authorization','sources':6941,'kinds':dict(counts),'parent_sources':source,'messages_sha256':sha(out/'messages.jsonl'),'lengths_sha256':sha(out/'G0-B-lengths.jsonl'),'selected_rows_byte_preserved':True,'rows_regenerated':0,'rows_replayed':0,'new_model_inference':False,'excluded_B1_B6':39,'masked_sources':masked,'native_qwen3_tokens':tokens,'native_supervised_tokens':supervised,'contains_train_split_dev_ancestors':True,'g1_eligible':False,'g3_frozen':False,'launch_authorized':False,'selection_metric':'public only; H20 collapse alarm only','launch_condition':'13 November public >= pre-promotion BEST+0.6 under codex-v21 P4; otherwise skip by noon','recipe_pending':'same winning recipe at half learning rate; <=6h one short pass'}
(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
