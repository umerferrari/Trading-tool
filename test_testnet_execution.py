import json
from pathlib import Path
import tempfile
import unittest
from testnet_execution import exercise,reconcile,validate_order,write_journal,TESTNET

class Fake:
    address='0xfixture'
    def __init__(self,fail=False,filled=False):self.calls=[];self.fail=fail;self.filled=filled
    def mid(self,c):return 100
    def positions(self):return [{'position':{'szi':'0.1'}}] if self.filled and 'place' in self.calls else []
    def orders(self):return []
    def place(self,*args):
        self.calls.append('place')
        if self.fail:raise TimeoutError()
        return {'status':'ok','response':{'data':{'statuses':[{'resting':{'oid':123}}]}}}
    def cancel(self,*args):self.calls.append('cancel')
    def query(self,*args):self.calls.append('query');return {'status':'order','order':{'status':'filled' if self.filled else 'canceled'}}

class LifecycleTests(unittest.TestCase):
    def test_happy_path_and_no_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'order.json';a=Fake();r=exercise(a,'ETH',.2,98,p);self.assertEqual(r['result'],'verified canceled / flat');self.assertEqual(a.calls,['place','cancel','query']);self.assertEqual(r['network'],TESTNET)
            with self.assertRaises(FileExistsError):exercise(a,'ETH',.2,98,p)
            self.assertEqual(a.calls.count('place'),1)
    def test_ambiguous_submit_still_reconciles(self):
        with tempfile.TemporaryDirectory() as d:
            a=Fake(fail=True);r=exercise(a,'ETH',.2,98,Path(d)/'j');self.assertEqual(r['submission'],'unknown');self.assertEqual(a.calls,['place','cancel','query'])
    def test_fill_not_reported_as_cancel_success(self):
        with tempfile.TemporaryDirectory() as d:
            a=Fake(filled=True);p=Path(d)/'j';r=exercise(a,'ETH',.2,98,p);self.assertEqual(r['result'],'manual reconciliation required');self.assertEqual(r['nonzero_position_count'],1)
    def test_limits(self):
        for c,q,p,m in [('ETH',1,98,100),('ETH',.2,100,100),('ETH',.2,float('nan'),100),('DOGE',.2,98,100)]:
            with self.assertRaises(ValueError):validate_order(c,q,p,m)
    def test_wrong_network_refused(self):
        with tempfile.TemporaryDirectory() as d:
            a=Fake();p=Path(d)/'j';r=exercise(a,'ETH',.2,98,p);r['network']='https://api.hyperliquid.xyz';a.calls=[]
            with self.assertRaises(ValueError):reconcile(a,r,p)
            self.assertEqual(a.calls,[])
    def test_symlink_journal_refuses_before_order_or_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);victim=root/'victim';victim.write_text('untouched')
            path=root/'link';path.symlink_to(victim);a=Fake()
            with self.assertRaises((ValueError,FileExistsError)):exercise(a,'ETH',.2,98,path)
            self.assertEqual(a.calls,[])
            with self.assertRaises(ValueError):write_journal(path,{'test':True})
            self.assertEqual(victim.read_text(),'untouched')
    def test_private_journal_and_acknowledgment_before_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'order.json'
            class Inspect(Fake):
                def cancel(self,*args):
                    self_case.assertEqual(json.loads(p.read_text())['submission'],'resting acknowledged')
                    super().cancel(*args)
            self_case=self
            r=exercise(Inspect(),'ETH',.2,98,p)
            self.assertEqual(r['result'],'verified canceled / flat')
            self.assertEqual(p.stat().st_mode&0o777,0o600)
            self.assertEqual(list(Path(d).iterdir()),[p])
if __name__=='__main__':unittest.main()
