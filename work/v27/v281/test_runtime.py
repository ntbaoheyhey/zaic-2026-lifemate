import copy,importlib.util,sys,unittest
from pathlib import Path
from unittest.mock import patch
from common import ROOT,HERE,runtime,combine,parent
sys.path.insert(0,str(ROOT/'tests'))
from test_v23_soup import SoupNumericalTests as BaseNumericalTests
from v208_merge_probe import merge_without_embedding_drift
R=runtime()
class Numerical(BaseNumericalTests):
 def test_matches_full_merged_average_including_logits_and_bounded_chunks(self):
  import torch
  for n in (2,4,5):
   for i in range(len(self.adapters),n):
    p=Path(self.directory.name)/str(i);self.make_adapter(p,i+1);self.adapters.append(p)
   parents=[merge_without_embedding_drift(self.load(i)) for i in range(n)]
   expected=copy.deepcopy(parents[0])
   with torch.no_grad():
    for name,param in expected.named_parameters():
     param.copy_(torch.stack([dict(p.named_parameters())[name].float() for p in parents]).mean(0).half())
   for budget in (7,4096):
    sizes=[];original=R.copy_uniform
    def observed(dst,values):sizes.append(dst.numel());return original(dst,values)
    with patch.object(R,'copy_uniform',side_effect=observed):actual=R.merge_soup(self.load(0),self.adapters[1:n],chunk_elements=budget)
    self.assertLessEqual(max(sizes),budget)
    for name,p in actual.named_parameters():self.assertTrue(torch.equal(p,dict(expected.named_parameters())[name]),(n,budget,name))
    self.assertTrue(torch.equal(actual.get_input_embeddings().weight,self.base.get_input_embeddings().weight))
    self.assertNotEqual(actual.get_input_embeddings().weight.data_ptr(),actual.get_output_embeddings().weight.data_ptr())
    with torch.no_grad():torch.testing.assert_close(actual(torch.tensor([[1,3,8,12]])).logits,expected(torch.tensor([[1,3,8,12]])).logits,rtol=0,atol=0)
 def test_module_mismatch_fails_before_changing_base_weights(self):
  import torch
  p=Path(self.directory.name)/'mismatch';self.make_adapter(p,3,['q_proj','lm_head']);m=self.load(0)
  before={n:p.clone() for n,p in m.named_parameters() if 'lora_' not in n}
  with self.assertRaises(ValueError):R.merge_soup(m,[p])
  for n,p in m.named_parameters():
   if n in before:self.assertTrue(torch.equal(before[n],p))
 def test_attach_adapter_checks_both_parents_and_keeps_i10_cache(self):
  from types import SimpleNamespace
  specmod=importlib.util.spec_from_file_location('v281_eval',HERE/'runtime/v20_g1_evaluate.py')
  E=importlib.util.module_from_spec(specmod);specmod.loader.exec_module(E)
  for n in (2,4,5):
   for i in range(len(self.adapters),n):
    p=Path(self.directory.name)/str(i);self.make_adapter(p,i+1);self.adapters.append(p)
   specs=[parent(c)[2] for c in {2:[720,1080],4:[720,1080,1440,2600],5:[360,720,1080,1440,2600]}[n]]
   combined=combine(specs)
   sample=SimpleNamespace(backend=SimpleNamespace(model=copy.deepcopy(self.base)),asr_count=0)
   settings={'fit_spec':combined,'training':'main','soup_training':'second','model':'base'}
   with patch.dict(sys.modules,{'v23_soup':R}), patch.object(E,'verify_fit_checkpoint',side_effect=[(p,{}) for p in self.adapters[:n]]) as verify, patch('v208_g1_eval_worker.locate_training',side_effect=['extra'+str(i) for i in range(n-2)]) as locate:
    E.attach_adapter(sample,settings)
   self.assertEqual(verify.call_count,n)
   self.assertEqual([c.args[2] for c in verify.call_args_list],[combined,*specs[1:]])
   self.assertEqual([c.args[1] for c in locate.call_args_list],specs[2:])
   self.assertTrue(sample.backend.prefix_cache.exact_boundary)
   self.assertTrue(sample.merge_receipt['unchanged'])
   self.assertEqual(sample.merge_receipt['soup']['coefficients'],[1/n]*n)
   self.assertFalse(any('lora_' in name for name,_ in sample.backend.model.named_parameters()))
   if n>2:
    sample.backend.model=copy.deepcopy(self.base)
    with patch.dict(sys.modules,{'v23_soup':R}), patch.object(E,'verify_fit_checkpoint',side_effect=[(self.adapters[0],{}),(self.adapters[1],{}),ValueError('bad extra hash')]), patch('v208_g1_eval_worker.locate_training',return_value='extra'), self.assertRaisesRegex(ValueError,'bad extra hash'):
     E.attach_adapter(sample,settings)
class Contract(unittest.TestCase):
 def test_registered_specs_and_refusals(self):
  from common import REGISTRY
  for cfg in REGISTRY.values():
   spec=combine([parent(c)[2] for c in cfg['counts']]);n=len(cfg['counts']);self.assertEqual(len(R.parent_specs(spec)),n)
   for change in ('duplicate','base','alpha','coefficient','nested'):
    s=copy.deepcopy(spec)
    if change=='duplicate':s['soup']['second']={k:v for k,v in s.items() if k!='soup'}
    elif change=='base':s['soup']['second']['base_sha256']={}
    elif change=='alpha':s['alpha']=.5
    elif change=='coefficient':s['soup']['coefficients'][0]=.7
    else:s['soup']['second']['soup']={}
    with self.subTest(n=n,change=change),self.assertRaises(ValueError):R.parent_specs(s)
del BaseNumericalTests
if __name__=='__main__':unittest.main()
