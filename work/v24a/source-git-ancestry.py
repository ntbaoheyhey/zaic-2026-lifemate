import hashlib,json,subprocess
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
review=Path('outputs/handoff/v22/C/dossier-leak-check.json')
rows=[r for r in json.loads(review.read_text())['files'] if r.get('listening_note_violations') and '/stages/' in r['path']]
items={}
for row in rows:
 tail=row['path'].split('/stages/',1)[1];stage,rel=tail.split('/',1)
 original=Path('outputs/handoff/v22/C/reproduction-source-review/stages')/tail
 assert hashlib.sha256(original.read_bytes()).hexdigest()==row['sha256']
 key=(rel,row['sha256'])
 items.setdefault(key,{'relative_path':rel,'sha256':row['sha256'],'git_blob':subprocess.check_output(['git','hash-object',str(original)],text=True).strip(),'stages':[]})['stages'].append(stage)
def lookup(entry):
 raw=subprocess.check_output(['git','log','--all','--format=%H%x09%cI','--find-object='+entry['git_blob'],'--',entry['relative_path']],text=True)
 matches=[]
 for line in raw.splitlines():
  commit,stamp=line.split('\t')
  ref=commit+':'+entry['relative_path']
  match=subprocess.run(['git','rev-parse','--verify',ref],capture_output=True,text=True)
  if match.returncode==0 and match.stdout.strip()==entry['git_blob']:
   content=subprocess.check_output(['git','show',ref])
   assert hashlib.sha256(content).hexdigest()==entry['sha256']
   matches.append({'commit':commit,'committed_at':stamp})
 entry['matching_historical_commits']=matches
 entry['status']='EXACT_GIT_SOURCE_BYTES_FOUND' if matches else 'NOT_FOUND_IN_LOCAL_HISTORY'
 print(json.dumps({'file':entry['relative_path'],'stages':len(entry['stages']),'matches':len(matches)}),flush=True)
 return entry
with ThreadPoolExecutor(max_workers=4) as pool:
 result=list(pool.map(lookup,items.values()))
doc={'session':'A','time':datetime.now().astimezone().isoformat(),'scope':'Exact historical source bytes and Git ancestry only; no exemption from C unchanged lexical guard','review_receipt':str(review),'review_receipt_sha256':hashlib.sha256(review.read_bytes()).hexdigest(),'blocked_stage_files':len(rows),'unique_source_versions':len(result),'entries':result,'all_source_bytes_unchanged':True,'public_content_read':False,'code_modified':False,'source_scan_clearance':False,'next':'C can review original unchanged Git sources against its policy. No complete dossier or leak clearance is claimed.'}
p=Path('outputs/handoff/v22/A-source-provenance/historical-source-git-ancestry.json');p.write_text(json.dumps(doc,indent=2)+'\n')
print(json.dumps({'receipt':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'stage_files':len(rows),'unique_source_versions':len(result),'matched':sum(e['status']=='EXACT_GIT_SOURCE_BYTES_FOUND' for e in result)}),flush=True)
