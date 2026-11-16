import copy,importlib.util,unittest
from datetime import datetime
from unittest.mock import Mock
from common import HERE,REGISTRY,FINISH,job,runtime,combine,parent

def module(name):
 spec=importlib.util.spec_from_file_location('v281_'+name,HERE/(name+'.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
L=module('launch_public');E=module('launch_merge');X=module('export_remote')
class LaunchTests(unittest.TestCase):
 def test_names_and_owned_window(self):
  names=[L.input_slug(job(k)) for k in REGISTRY];self.assertEqual(len(set(names)),4);self.assertTrue(all(6<=len(n)<=50 for n in names))
  lanes={'lanes':{'M':{'accounts':['acc21','acc13']}},'transfers':[]};stamp=datetime.fromisoformat('2026-11-16T14:30:00+07:00')
  L.require_window('acc21',lanes,9000,FINISH,stamp)
  for account,t in [('acc13',stamp),('acc99',stamp),('acc21',stamp.replace(hour=15,minute=1))]:
   with self.assertRaises(AssertionError):L.require_window(account,lanes,9000,FINISH,t)
  with self.assertRaises(AssertionError):L.require_window('acc21',lanes,11000,FINISH,stamp)
 def test_physical_budget_and_unknown_active(self):
  cap={'wall_cap_hours':1,'physical_gpu_hour_cap':2};t=datetime.fromisoformat('2026-11-16T14:30:00+07:00')
  self.assertEqual(E.export_budget(cap,t)[0],2)
  for c,stamp in [({**cap,'physical_gpu_hour_cap':1},t),(cap,t.replace(hour=15,minute=1))]:
   with self.assertRaises(ValueError):E.export_budget(c,stamp)
  with self.assertRaises(ValueError):L.physical_reservations({'claims':[{'job':'unknown','account':'acc21','status':'running','gpu_hours_estimate':1}]},'acc21')
 def test_export_composes_exact_parents_and_fails_before_bake(self):
  specs=[parent(c)[2] for c in (720,1080,1440,2600)];settings={'fit_spec':combine(specs),'training':'first'};before=copy.deepcopy(settings)
  locate=Mock(return_value='second');bake=Mock(return_value='result')
  self.assertEqual(X.bake_with_second(settings,bake=bake,locate=locate,second_spec=runtime().second_spec,inputs='inputs',destination='stage'),'result')
  self.assertEqual(settings,before);self.assertEqual(bake.call_args.args[0]['fit_spec'],before['fit_spec']);self.assertEqual(bake.call_args.args[0]['soup_training'],'second')
  locate.assert_called_once_with('inputs',specs[1],flat_destination='stage')
  bake.reset_mock()
  with self.assertRaises(ValueError):X.bake_with_second(settings,bake=bake,locate=Mock(side_effect=ValueError('missing')),second_spec=runtime().second_spec,inputs='inputs',destination='stage')
  bake.assert_not_called()
if __name__=='__main__':unittest.main()
