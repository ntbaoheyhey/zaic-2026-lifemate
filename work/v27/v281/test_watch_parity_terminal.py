import unittest
from watch_parity_terminal import action

class TerminalOnly(unittest.TestCase):
    def test_nonterminal_never_collects(self):
        for status in ('RUNNING','QUEUED'):
            self.assertEqual(action(status,False,False,False),'wait')

    def test_terminal_collect_then_check_once(self):
        self.assertEqual(action('COMPLETE',False,False,False),'collect')
        self.assertEqual(action('COMPLETE',True,True,False),'check')
        self.assertEqual(action('COMPLETE',True,True,True),'done')
        self.assertEqual(action('ERROR',False,False,False),'collect')

    def test_partial_or_inconsistent_receipt_refused(self):
        with self.assertRaises(AssertionError):
            action('COMPLETE',True,False,False)
        with self.assertRaises(AssertionError):
            action('COMPLETE',False,False,True)

if __name__ == '__main__':
    unittest.main()
