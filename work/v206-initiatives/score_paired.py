"""Compare immutable completed pilot reports; no promotion or gate relaxation."""
import argparse,hashlib,json,math,statistics
from pathlib import Path


def paired_speed(baseline,candidate):
 def durations(rows):
  values={}
  for previous,row in zip(rows,rows[1:]):
   elapsed=row['seconds']-previous['seconds']
   if elapsed<=0 or not math.isfinite(elapsed):raise ValueError('Invalid measured optimizer clock')
   values[row['attempt']]=(row['epoch'],row['source'],elapsed,row['skipped'])
  return values
 left,right=map(durations,(baseline,candidate));keys=sorted(left.keys()&right.keys());pairs=[]
 for key in keys:
  a,b=left[key],right[key]
  if a[:2]!=b[:2]:raise ValueError('Different source order; cannot pair speed')
  if not a[3] and not b[3]:pairs.append(a[2]/b[2])
 return {'paired_successful_steps':len(pairs),'median_speedup':statistics.median(pairs) if pairs else None,'scope':'Same source/epoch/attempt;first model-load step and either skipped update excluded;not A30 inference latency'}


def compare(initiative,baseline,candidate,speed):
 if initiative not in {'I01','I03'}:raise ValueError('Unknown initiative')
 for report in (baseline,candidate):
  if report.get('teacher_forced',{}).get('complete_sources') is not True or any(report.get('panels',{}).get(p,{}).get('complete') is not True for p in ('train100','h50')):
   return {'status':'INCOMPLETE','quality_passed':False,'g0_status':candidate.get('status'),'promotion':False}
  teacher=report['teacher_forced']
  if (teacher['targets'],teacher['current_targets'])!=(501,319):raise ValueError('Fixed teacher denominator changed')
  values=[teacher['current_exact_action_percent']]+[report['panels'][p]['score'] for p in ('train100','h50')]
  if any(not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=100 for v in values):raise ValueError('Invalid quality score')
  if any(type(report['panels'][p]['execution_errors']) is not int for p in ('train100','h50')):raise ValueError('Missing explicit execution errors')
 delta={'current_exact':candidate['teacher_forced']['current_exact_action_percent']-baseline['teacher_forced']['current_exact_action_percent']}
 delta.update({p:candidate['panels'][p]['score']-baseline['panels'][p]['score'] for p in ('train100','h50')})
 no_new_errors=all(candidate['panels'][p]['execution_errors']<=baseline['panels'][p]['execution_errors'] for p in ('train100','h50'))
 if initiative=='I01':passed=delta['current_exact']>=10 and delta['train100']>=10 and delta['h50']>=-2 and no_new_errors
 else:
  if not speed['paired_successful_steps'] or speed['median_speedup'] is None:return {'status':'INCOMPLETE_SPEED','quality_passed':False,'delta':delta,'promotion':False}
  passed=delta['train100']>=0 and delta['h50']>=0 and speed['median_speedup']>1 and no_new_errors
 return {'status':'PASS' if passed else 'FAIL','quality_passed':passed,'delta':delta,'no_new_execution_errors':no_new_errors,'speed':speed,'g0_status':candidate['status'],'g0_passed':candidate['status']=='PASS','promotion':False,'limitation':'Paired single-run pilot,not a public gain;fixed G0/G1/public/S2 requirements remain unchanged'}


def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--initiative',required=True,choices=['I01','I03'])
 for key in ['baseline','candidate','baseline-steps','candidate-steps','output']:p.add_argument('--'+key,required=True,type=Path)
 a=p.parse_args();assert not a.output.exists()
 load=lambda f:json.loads(f.read_text());rows=lambda f:[json.loads(x) for x in f.read_text().splitlines()]
 result=compare(a.initiative,load(a.baseline),load(a.candidate),paired_speed(rows(a.baseline_steps),rows(a.candidate_steps)))
 result['initiative']=a.initiative;result['input_sha256']={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in [a.baseline,a.candidate,a.baseline_steps,a.candidate_steps]}
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
