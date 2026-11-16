"""Assemble exact immutable receipts and run the existing full634 parity gate."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from kaggle_common import BUS, atomic_json, load, locked, now, sha
from v22_results import append_results
from v24_release_parity import p50_comparison, read_rows, timing

p=argparse.ArgumentParser()
p.add_argument('--p50',nargs=2,required=True)
p.add_argument('--p30',nargs=2)
p.add_argument('--notebook')
p.add_argument('--release-root', default='outputs/release/v24-solution1')
a=p.parse_args()
container=Path(a.release_root)
assert container in (Path('outputs/release/v24-solution1'), Path('outputs/release/v24-solution1-c21-013'))
release=load(container/'context/release.json')
if (container/'source-correction.json').exists():
 merged={'release_sha256':load(container/'source-correction.json')['qualified_release_sha256']}
else:
 merged=load(container/'merge-collection.json')
reference=Path('../../')/load(BUS/'A2B.json')['solution1_llm']['public_file']
assert sha(reference)==release['reference_public_sha256']
evidence=container/'parity-evidence';evidence.mkdir(exist_ok=True)

def phase(job,mode,shard=None):
 root=Path('outputs/kaggle')/job/'collected';r=load(root/'collection.json')
 assert r['status']=='COMPLETE_COMPARISON_PENDING' and r['mode'] in (mode, 'paired')
 assert r['source_commit']==release['source_commit'] and (shard is None or r['shard']==shard)
 for name,pin in r['files_sha256'].items():assert sha(root/name)==pin
 if r['mode']=='paired':
  assert mode in ('p50','p30')
  r={**r,**r['phases'][mode]}
  root=Path(r['phase_root'])
 result=load(root/'qualification-result.json')
 assert result['release_sha256']==merged['release_sha256'] == sha(root/'qualified-release.json')
 assert result['mode']==mode and result['shard']==r['shard']
 assert result['source_commit']==release['source_commit']
 return Path(r['prediction']),root,r

def join(mode,jobs):
 parts=[phase(job,mode,index) for index,job in enumerate(jobs)]
 for suffix in ['.jsonl','.traces.jsonl']:
  target=evidence/(mode+suffix)
  raw=b''.join(pred.with_suffix(suffix).read_bytes() for pred,_,_ in parts)
  if target.exists():assert target.read_bytes()==raw,'Never replace different parity evidence'
  else:target.write_bytes(raw)
 return parts

with locked(BUS/'B-NOW.md'):
 q=BUS/'B-NOW.md';lines=q.read_text().splitlines();lines[3]='Current action: review full634 S1 parity;retain every mismatch;no seal before all gatesPASS.';lines[-1]='Updated: '+now().isoformat();q.write_text('\n'.join(lines)+'\n')
p50=join('p50',a.p50)
reference_rows=read_rows(reference,timed=False);rows=read_rows(evidence/'p50.jsonl',timed=True)
report=p50_comparison(reference_rows,rows)
report.update(time=now().isoformat(),source_commit=release['source_commit'],latency=timing(rows),reference_sha256=sha(reference),p50_sha256=sha(evidence/'p50.jsonl'))
target=evidence/'p50-review.json'
if target.exists():
 old=load(target);assert {k:v for k,v in old.items() if k!='time'}=={k:v for k,v in report.items() if k!='time'}
else:
 atomic_json(target,report)
 append_results(BUS/'RESULTS.jsonl',[{'session':'B','time':report['time'],'model':'F5-c1646 alpha1 + W-PL all5036e4','checkpoint':'F5-c1646','metric':'s1_p50_identical','value':report['identical'],'job':','.join(a.p50),'samples':634,'latency':report['latency'],'report':str(target),'source_commit':release['source_commit']}])
print(json.dumps({'p50_identical':report['identical'],'samples':634,'differences':len(report['differences'])}),flush=True)
if not a.p30 and not a.notebook:raise SystemExit
assert a.p30 and a.notebook,'Full gate requires both P30 shards and the executed notebook'
p30=join('p30',a.p30)
notebook,notebook_root,note_receipt=phase(a.notebook,'notebook')
cli,_,_=p50[note_receipt['shard']]
assert note_receipt['seconds']==50
output=container/'parity.json'
args=[sys.executable,'scripts/v24_release_parity.py','--reference',str(reference),
      '--p50',str(evidence/'p50.jsonl'),'--p30',str(evidence/'p30.jsonl'),
      '--p30-traces',str(evidence/'p30.traces.jsonl'),'--output',str(output),
      '--source-commit',release['source_commit'],'--notebook',str(notebook),'--notebook-cli',str(cli),
      '--qualified-release',str(p50[0][1]/'qualified-release.json'),
      '--p50-runs',*[str(p.with_suffix('.run.json')) for p,_,_ in p50],
      '--p30-runs',*[str(p.with_suffix('.run.json')) for p,_,_ in p30],
      '--notebook-run',str(notebook.with_suffix('.run.json')),'--notebook-cli-run',str(cli.with_suffix('.run.json')),
      '--notebook-source',str(container/'context/predict_notebook.ipynb'),
      '--executed-notebook',str(notebook_root/'executed-notebook.ipynb'),
      '--data-root',os.environ.get('LIFEMATE_DATA_ROOT',str(Path.home()/'Downloads/train+public_test'))]
assert not output.exists(),'Retain earlier parity report;diagnose before selecting another attempt'
subprocess.run(args,check=True)
final=load(output)
with locked(BUS/'B2C.json'):
 d=load(BUS/'B2C.json');d['s1_parity']={'time':now().isoformat(),'status':final['status'],
  'path':str(output),'sha256':sha(output),'source_commit':release['source_commit'],
  'p50_identical':final['p50']['identical'],'p30_prefixes':len(final['p30']['deadline_prefixes']),
  'notebook_identical':final['notebook']['predictions_identical'],'notebook_time_policy':'Measured independently',
  'tar_sealed':False};d['updated']=now().isoformat();atomic_json(BUS/'B2C.json',d)
with (container/'STATE.md').open('a') as stream:stream.write('\nFull parity reviewed '+now().isoformat()+':'+final['status']+';report:'+str(output)+'. Image/smoke/tar checks remain.\n')
