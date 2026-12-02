import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from binance_structure import Candle, validate, features, candidate
from binance_watch import Journal, closed_event, send

STEP=900000

def candles(n=100,step=STEP):
    return [Candle(i*step,100,101,99,100,10) for i in range(n)]

class StructureTests(unittest.TestCase):
    def test_validation(self):
        rows=candles()
        validate(rows,STEP,100*STEP)
        with self.assertRaises(ValueError):validate(rows[:-1],STEP,100*STEP)
        with self.assertRaises(ValueError):validate(rows[:30]+rows[31:],STEP,100*STEP)
        with self.assertRaises(ValueError):validate(rows[:-1]+[Candle(99*STEP,100,98,99,100,10)],STEP,100*STEP)
    def test_flat_no_setup(self):
        self.assertIsNone(candidate(candles(400),candles(100,3600000),360000000))
    def test_sweep_and_gap(self):
        rows=candles()
        rows[90]=Candle(90*STEP,100,105,99,101,10)
        rows[-1]=Candle(99*STEP,101,106,99,100,20)
        self.assertTrue(features(rows)["sweep_high"])
        self.assertFalse(features(rows)["break_up"])
        rows[-1]=Candle(99*STEP,103,107,102,106,40)
        self.assertTrue(features(rows)["fvg_up"])
        self.assertTrue(features(rows)["break_up"])

class DeliveryTests(unittest.TestCase):
    def test_closed_only(self):
        d={"data":{"e":"kline","s":"BTCUSDT","E":2*STEP,"k":{"x":True,"i":"15m","s":"BTCUSDT","t":STEP,"T":2*STEP-1}}}
        self.assertEqual(closed_event(json.dumps(d),2*STEP+1),("BTCUSDT",2*STEP))
        self.assertIsNone(closed_event(json.dumps(d),2*STEP+90001))
        d["data"]["k"]["x"]=False
        self.assertIsNone(closed_event(json.dumps(d),2*STEP+1))
    def test_durable_dedupe(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"a.sqlite"
            j=Journal(p)
            self.assertTrue(j.reserve("BTCUSDT",123,{"status":"WATCHLIST_ONLY"}))
            j.state("BTCUSDT",123,"unknown")
            j.db.close()
            j=Journal(p)
            self.assertFalse(j.reserve("BTCUSDT",123,{}))
            j.db.close()
    @patch("binance_watch.request",side_effect=TimeoutError)
    def test_ambiguous_send_not_repeated(self,req):
        self.assertEqual(send("123:fake","123","test"),"unknown")
        req.assert_called_once()
    @patch("binance_watch.request",return_value={"ok":True})
    def test_free_send(self,req):
        self.assertEqual(send("123:fake","123","test"),"sent")
        self.assertFalse(req.call_args.args[1]["allow_paid_broadcast"])

if __name__=="__main__":unittest.main()
