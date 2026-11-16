"""Idle T4-pair admission with separate calendar and physical-hour units."""
import math
from common import ROOT
import kaggle_claims

def live_admission(api,metadata,document,session,account,hours,*,next_deadline,new_kernel,concurrency_path):
 if session!='V27' or account=='acc13' or hours not in (2,5):
  raise ValueError('Only registered idle W4b T4-pair budgets')
 if any(c.get('account')==account and c.get('status') in kaggle_claims.BUSY for c in document['claims']):
  raise ValueError('W4b public/export requires idle account; preserve existing work')
 evidence=kaggle_claims.live_admission(api,metadata,document,session,account,hours/2,
  next_deadline=next_deadline,new_kernel=new_kernel,concurrency_path=concurrency_path)
 if evidence['inventory_gpu_jobs'] or not evidence['inventory_idle']:
  raise ValueError('Require exhaustive live idle inventory')
 quota=evidence['gpu_hours_remaining']
 if not math.isfinite(quota) or quota<hours+1:
  raise ValueError('Quota must cover full physical pair cap plus1h')
 return {**evidence,'physical_gpu_hour_cap':hours,'wall_cap_hours':hours/2,'calendar_quota_units_separate':True}
