import unittest
from binance_market_gate import market_gate
from binance_replay import simulate
from binance_structure import Candle

class GateTests(unittest.TestCase):
    def setUp(self):
        self.now=100000
        self.p={"side":"LONG","entry":10,"stop":9.9,"targets":[10.3,10.4,10.5]}
        self.meta={"symbol":"XUSDT","status":"TRADING","contractType":"PERPETUAL","quoteAsset":"USDT","marginAsset":"USDT","filters":[
            {"filterType":"PRICE_FILTER","tickSize":".01","minPrice":".01","maxPrice":"10000"},
            {"filterType":"LOT_SIZE","stepSize":".01","minQty":".01","maxQty":"1000"},
            {"filterType":"MARKET_LOT_SIZE","stepSize":".01","minQty":".01","maxQty":"1000"},
            {"filterType":"MIN_NOTIONAL","notional":"5"}]}
        common={"symbol":"XUSDT","time":self.now}
        self.book={**common,"bidPrice":"9.999","askPrice":"10"}
        self.mark={**common,"markPrice":"10","indexPrice":"10","lastFundingRate":"0"}
        self.oi={**common,"openInterest":"1000"}
    def gate(self):
        return market_gate(self.p,self.meta,self.book,self.mark,self.oi,self.now)
    def test_allowed_research_only(self):
        g=self.gate()
        self.assertTrue(g["eligible"])
        self.assertFalse(g["execution_allowed"])
        self.assertFalse(g["a_plus"])
        self.assertIsNone(g["validated_probability"])
        self.assertLessEqual(float(g["planned_risk"]),.2)
    def test_exchange_min(self):
        self.meta["filters"][-1]["notional"]="50"
        self.assertEqual(self.gate()["reason"],"exchange_minimum_exceeds_risk_budget")
    def test_stale(self):
        self.oi["time"]-=15001
        self.assertEqual(self.gate()["reason"],"market_data_stale_or_mismatched")
    def test_spread(self):
        self.book["bidPrice"]="9.8"
        self.assertEqual(self.gate()["reason"],"spread_basis_or_funding")
    def test_funding(self):
        self.mark["lastFundingRate"]=".002"
        self.assertEqual(self.gate()["reason"],"spread_basis_or_funding")

class ReplayTests(unittest.TestCase):
    def test_intrabar_conflict_stop_first(self):
        p={"side":"LONG","entry":100,"stop":99,"targets":[102],"illustrative_notional":20}
        r=simulate(p,[Candle(0,100,103,98,102,100)])
        self.assertEqual(r["reason"],"stop")
        self.assertAlmostEqual(r["net_usdt"],-.24)
    def test_adverse_gap(self):
        p={"side":"SHORT","entry":100,"stop":101,"targets":[98],"illustrative_notional":20}
        bars=[Candle(0,100,100.5,99,100,10),Candle(900000,103,104,97,98,10)]
        r=simulate(p,bars)
        self.assertEqual(r["exit"],103)
        self.assertEqual(r["reason"],"stop")
    def test_entry_drift_reject(self):
        p={"side":"LONG","entry":100,"stop":99,"targets":[102],"illustrative_notional":20}
        self.assertIsNone(simulate(p,[Candle(0,100.5,103,99,102,10)]))

if __name__=="__main__":unittest.main()
