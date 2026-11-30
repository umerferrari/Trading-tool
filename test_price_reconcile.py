import unittest
from price_reconcile import compare
class PriceTests(unittest.TestCase):
    def test_same_bucket(self):
        def fetch(c,i,n,t):
            self.assertEqual((c,i,n,t),('BTC','1m',1,120000))
            return [(120000,100.)]
        r=compare('HYPERLIQUID:BTCUSDC.P','1m',60000,100.,fetch,120000)
        self.assertTrue(r['exact_match'])
        self.assertAlmostEqual(compare('HYPERLIQUID:BTCUSDC.P','1m',60000,101.,fetch,120000)['difference_bps'],100)
    def test_reject_wrong_market_open_or_future(self):
        for symbol,t in [('BINANCE:BTCUSDT',60000),('HYPERLIQUID:BTCUSDC.P',60001),('HYPERLIQUID:BTCUSDC.P',120000)]:
            with self.assertRaises(ValueError):compare(symbol,'1m',t,100,lambda *a:[],120000)
    def test_reject_mismatched_response(self):
        with self.assertRaises(ValueError):compare('HYPERLIQUID:BTCUSDC.P','1m',60000,100,lambda *a:[(180000,100)],120000)
