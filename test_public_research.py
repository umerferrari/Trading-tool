import unittest
from public_research import build_report
NOW=1800000000000
STEP=300000

def rows(*args):return [(NOW-(499-i)*STEP,100+i/100) for i in range(500)]
def trainer(p,provenance):return {'provenance':provenance,'count':len(p)},None,None
class PublicResearchTests(unittest.TestCase):
    def test_provenance(self):
        r=build_report(now=NOW,fetch=rows,train=trainer);self.assertEqual(r['as_of_ms'],NOW);self.assertEqual(r['report']['count'],500);self.assertIn('Hyperliquid public closed candles BTC 5m',r['report']['provenance'])
    def test_stale(self):
        with self.assertRaises(ValueError):build_report(now=NOW,fetch=lambda *a:[(t-STEP,p) for t,p in rows()],train=trainer)
    def test_missing(self):
        with self.assertRaises(ValueError):build_report(now=NOW,fetch=lambda *a:rows()[:-1],train=trainer)
    def test_bad_price(self):
        with self.assertRaises(ValueError):build_report(now=NOW,fetch=lambda *a:rows()[:-1]+[(NOW,float('nan'))],train=trainer)
    def test_each_market_provenance(self):
        for coin in ('BTC','ETH','SOL','HYPE','AVAX'):
            r=build_report(coin=coin,now=NOW,fetch=rows,train=trainer)
            self.assertEqual(r['market'],coin)
            self.assertIn(f'closed candles {coin} 5m',r['report']['provenance'])
