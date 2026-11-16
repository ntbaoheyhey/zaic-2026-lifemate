from pathlib import Path
p=Path(__file__).with_name('test_runtime.py')
s=p.read_text().replace('from test_v23_soup import SoupNumericalTests','from test_v23_soup import SoupNumericalTests as BaseNumericalTests').replace('class Numerical(SoupNumericalTests):','class Numerical(BaseNumericalTests):')
s=s.replace(' def test_attach_adapter_checks_both_parents_and_keeps_i10_cache(self):pass', ''' def test_attach_adapter_checks_both_parents_and_keeps_i10_cache(self):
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
     E.attach_adapter(sample,settings)''')
s=s.replace("if __name__=='__main__':unittest.main()", "del BaseNumericalTests\nif __name__=='__main__':unittest.main()")
p.write_text(s)
