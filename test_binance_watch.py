import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from binance_structure import Candle, validate, features, candidate
from binance_watch import Journal, closed_event, send, evaluate_event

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

class AlertPolicyTests(unittest.IsolatedAsyncioTestCase):
    async def test_failed_strategy_is_local_only_by_default(self):
        closed=100000
        journal=Mock()
        journal.reserve.return_value=True
        p={"side":"LONG","closed_at":closed}
        gate={"eligible":True}
        with patch("binance_watch.now_ms",return_value=closed+100), \
             patch("binance_watch.history",return_value=[]), \
             patch("binance_watch.candidate",return_value=p), \
             patch("binance_watch.market_snapshot",return_value=({}, {}, {}, {})), \
             patch("binance_watch.market_gate",return_value=gate), \
             patch("binance_watch.send") as sender:
            await evaluate_event(journal,"123:fake","123",("ETHUSDT",closed),False)
            sender.assert_not_called()
            journal.state.assert_called_once_with("ETHUSDT",closed,"local-only")
    async def test_stale_event_has_no_side_effect(self):
        journal=Mock()
        with patch("binance_watch.now_ms",return_value=200000), patch("binance_watch.history") as history:
            await evaluate_event(journal,"123:fake","123",("ETHUSDT",100000),True)
            history.assert_not_called()
            journal.reserve.assert_not_called()


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.plan = {"side":"LONG","entry":100,"stop":99,"targets":[102],
                     "illustrative_notional":20}

    def test_ambiguous_candle_uses_stop_first(self):
        from binance_replay import simulate
        result = simulate(self.plan,[Candle(0,100,103,98,102,10)])
        self.assertEqual(result["reason"],"stop")
        self.assertEqual(result["exit"],99)
        self.assertAlmostEqual(result["net_usdt"],-.24)

    def test_gap_stop_uses_adverse_open(self):
        from binance_replay import simulate
        result = simulate(self.plan,[Candle(0,100,101,99.5,100,10),
                                     Candle(STEP,97,98,96,97,10)])
        self.assertEqual(result["reason"],"stop")
        self.assertEqual(result["exit"],97)
        self.assertAlmostEqual(result["net_usdt"],-.64)

    def test_short_target_includes_round_trip_cost(self):
        from binance_replay import simulate
        plan = dict(self.plan,side="SHORT",stop=101,targets=[98])
        result = simulate(plan,[Candle(0,100,100.5,97,98,10)])
        self.assertEqual(result["reason"],"target")
        self.assertAlmostEqual(result["net_usdt"],.36)

    def test_invalid_entry_or_cost(self):
        from binance_replay import simulate
        self.assertIsNone(simulate(self.plan,[Candle(0,101,103,100,102,10)]))
        with self.assertRaises(ValueError):
            simulate(self.plan,[Candle(0,100,101,99,100,10)],cost_rate=-.01)

    def test_replay_only_passes_closed_candles_to_strategy(self):
        from binance_replay import replay, FAST, SLOW
        def no_signal(fast,slow,closed,capital):
            self.assertEqual(fast[-1].t+FAST,closed)
            self.assertLessEqual(slow[-1].t+SLOW,closed)
            self.assertLess(closed-(slow[-1].t+SLOW),SLOW)
            self.assertEqual(len(fast),100)
            self.assertEqual(len(slow),100)
            return None
        with patch("binance_replay.candidate",side_effect=no_signal) as strategy:
            report = replay(candles(460,FAST),candles(115,SLOW),400*FAST,460*FAST)
        self.assertGreater(strategy.call_count,0)
        self.assertEqual(report["total"]["trades"],0)
        self.assertEqual(report["ending_equity"],20)
        self.assertFalse(report["production_accepted"])
        self.assertIsNone(report["validated_probability"])

if __name__=="__main__":unittest.main()
