import unittest
from unittest.mock import Mock,patch
import admission
class AdmissionTests(unittest.TestCase):
 def call(self,hours=5,claims=None):return admission.live_admission(None,None,{'claims':claims or []},'V27','acc21',hours,next_deadline='real',new_kernel='new',concurrency_path='concurrency')
 def test_physical_quota_and_real_calendar(self):
  with patch.object(admission.kaggle_claims,'live_admission',return_value={'inventory_gpu_jobs':[],'inventory_idle':True,'gpu_hours_remaining':6}) as mock:
   self.assertEqual(self.call()['physical_gpu_hour_cap'],5)
   self.assertEqual(mock.call_args.args[5],2.5);self.assertEqual(mock.call_args.kwargs['next_deadline'],'real')
  with patch.object(admission.kaggle_claims,'live_admission',return_value={'inventory_gpu_jobs':[],'inventory_idle':True,'gpu_hours_remaining':5.999}),self.assertRaises(ValueError):self.call()
 def test_foreign_or_owned_busy_and_remote_busy_refused(self):
  with patch.object(admission.kaggle_claims,'live_admission') as mock,self.assertRaises(ValueError):self.call(claims=[{'account':'acc21','status':'running'}])
  mock.assert_not_called()
  with patch.object(admission.kaggle_claims,'live_admission',return_value={'inventory_gpu_jobs':['x'],'inventory_idle':False,'gpu_hours_remaining':20}),self.assertRaises(ValueError):self.call()
 def test_original_deadline_and_inventory_errors_propagate(self):
  for reason in ('deadline','unclaimed live GPU'):
   with patch.object(admission.kaggle_claims,'live_admission',side_effect=ValueError(reason)),self.assertRaisesRegex(ValueError,reason):self.call()
if __name__=='__main__':unittest.main()
