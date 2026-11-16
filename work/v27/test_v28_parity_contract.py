import copy
import sys
import unittest
from pathlib import Path
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/'.worktrees/ship/scripts'),str(root/'.worktrees/ship/src'),str(root/'work/v27')]
from v28_parity_contract import p50_v28

class PrefixGate(unittest.TestCase):
    def fixture(self,n=4):
        refs=[{'id':f'x{i}','tool_calls':[{'name':'a','arguments':{}},{'name':'b','arguments':{}}],'state_hash':'full'} for i in range(n)]
        rows=[{**copy.deepcopy(r),'time':49000} for r in refs]
        traces=[{'id':r['id'],'stop_reason':'hard_timeout','watchdog_fired':True,'watchdog_seconds':50,
                 'model_work_seconds':48.5,'execution_error':False,'state_hash_known':True,
                 'actual_calls_complete':True,'elapsed_seconds':49.0} for r in refs]
        return refs,rows,traces
    def test_exact(self):
        r,a,t=self.fixture()
        self.assertTrue(p50_v28(r,a,t,4)['v28_identity_pass'])
    def test_three_prefixes_allowed_four_refused(self):
        for count,expected in [(3,True),(4,False)]:
            r,a,t=self.fixture()
            for row in a[:count]:
                row['tool_calls']=row['tool_calls'][:1]
                row['state_hash']='prefix'
            self.assertEqual(p50_v28(r,a,t,4)['v28_identity_pass'],expected)
    def test_requires_real_hard_timeout_and_exact_prefix(self):
        for key,value in [('watchdog_fired',False),('watchdog_seconds',30),('execution_error',True),
                          ('state_hash_known',False),('actual_calls_complete',False),('elapsed_seconds',27.0)]:
            r,a,t=self.fixture()
            a[0]['tool_calls']=a[0]['tool_calls'][:1]
            t[0][key]=value
            self.assertFalse(p50_v28(r,a,t,4)['v28_identity_pass'],key)
        r,a,t=self.fixture()
        a[0]['tool_calls']=a[0]['tool_calls'][1:]
        self.assertFalse(p50_v28(r,a,t,4)['v28_identity_pass'])
    def test_state_only_difference_not_exception(self):
        r,a,t=self.fixture()
        a[0]['state_hash']='different'
        self.assertFalse(p50_v28(r,a,t,4)['v28_identity_pass'])
    def test_wrong_order_refused(self):
        r,a,t=self.fixture()
        a.reverse()
        with self.assertRaises(ValueError):
            p50_v28(r,a,t,4)
if __name__=='__main__':
    unittest.main()
