import unittest
from price_reference_csv import reconcile, utc_ms
class ReferenceTests(unittest.TestCase):
    def test_match_and_difference(self):
        t=1700000040000
        rows=[{'time':str(t),'close':'100.00'},{'time':str(t+60000),'close':'101'}]
        def fetch(c,i,n,end):
            self.assertEqual((c,i,n,end),('BTC','1m',2,t+120000))
            return [(t+60000,100),(t+120000,100)]
        r=reconcile('HYPERLIQUID:BTCUSDC.P','1m',rows,fetch,t+120000)
        self.assertEqual((r['exact_matches'],r['different']),(1,1));self.assertAlmostEqual(r['max_abs_difference_bps'],100)
    def test_reject_duplicates_open_and_wrong_market(self):
        t=1700000040000
        row={'time':str(t),'close':'100'}
        for symbol,rows,now in [('BINANCE:BTCUSDT',[row],t+60000),('HYPERLIQUID:BTCUSDC.P',[row,row],t+60000),('HYPERLIQUID:BTCUSDC.P',[row],t)]:
            with self.assertRaises(ValueError):reconcile(symbol,'1m',rows,lambda *a:[],now)
    def test_reject_missing_and_nonfinite(self):
        t=1700000040000
        with self.assertRaises(ValueError):reconcile('HYPERLIQUID:BTCUSDC.P','1m',[{'time':str(t),'close':'100'}],lambda *a:[],t+60000)
        with self.assertRaises(ValueError):reconcile('HYPERLIQUID:BTCUSDC.P','1m',[{'time':str(t),'close':'NaN'}],lambda *a:[],t+60000)
    def test_timezone_binding(self):
        self.assertEqual(utc_ms('2026-12-01T11:00:00+05:00'),utc_ms('2026-12-01T06:00:00Z'))
        with self.assertRaises(ValueError):utc_ms('2026-12-01T06:00:00')
