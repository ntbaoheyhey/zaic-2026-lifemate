import importlib.util,unittest
from common import HERE,REGISTRY,job

def module(name):
 s=importlib.util.spec_from_file_location('v281_'+name,HERE/(name+'.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
P=module('collect_public');E=module('collect_merge')
class CollectionTests(unittest.TestCase):
 def test_public_boundaries(self):
  files={'input-provenance.json':10,'p0/public.jsonl':20,'p1/public.traces.jsonl':30,'models/weight.safetensors':999999999,'../secret':20,'labels.json':80}
  self.assertEqual(set(P.selection(files)),{'input-provenance.json','p0/public.jsonl','p1/public.traces.jsonl'})
  with self.assertRaises(ValueError):P.selection({'p0/public.jsonl':64*2**20+1})
  self.assertEqual(set(P.JOBS.values()),{job(k) for k in REGISTRY})
 def test_export_never_downloads_weights(self):
  files={'runtime.json':10,'merge-result.json':30,'release/package/models/llm/model.safetensors':12000000000,'release/package/models/llm/merge-receipt.json':200}
  self.assertEqual(set(E.metadata_selection(files)),{'runtime.json','merge-result.json','release/package/models/llm/merge-receipt.json'})
  with self.assertRaises(ValueError):E.metadata_selection({'runtime.json':8*2**20+1})
if __name__=='__main__':unittest.main()
