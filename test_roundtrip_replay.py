import unittest
from roundtrip_replay import roundtrip,observation,parse_capture,capture_books
T=1800000000000
END=(T//60000+1)*60000+300000
def row(t,bid,ask,size=10,coin='BTC',event_time=None):
    return {'received_at_ms':t,'book':{'coin':coin,'time':t if event_time is None else event_time,'levels':[[{'px':str(bid),'sz':str(size)}],[{'px':str(ask),'sz':str(size)}]]}}
def cap(*rows):return {'schema':1,'source':'Hyperliquid public l2Book REST','market':'BTC','snapshots':list(rows)}
def event(direction='long'):return {'id':'setup','event':'DETECTED','coin':'BTC','direction':direction,'firstSeen':T,'entry':100}
class RoundtripTests(unittest.TestCase):
    def test_long_and_short_fees_and_latency(self):
        for direction,bid,ask,a,b in [('long',110,111,101,110),('short',89,90,99,90)]:
            r=roundtrip(event(direction),cap(row(T+10,1,2),row(T+100,99,101),row(END+100,bid,ask)))
            self.assertAlmostEqual(r['net_pnl_usd'],2.5*(abs(b-a)-.0005*(a+b)))
            self.assertEqual(r['entry']['snapshot_ts'],T+100);self.assertEqual(r['exit']['snapshot_ts'],END+100)
            self.assertEqual(r['entry']['vwap'],a);self.assertEqual(r['exit']['vwap'],b)
    def test_missing_and_partial_legs(self):
        for rows in [(row(T+10,99,101),),(row(T+100,99,101,.1),row(END+100,110,111)),(row(T+100,99,101),row(END+100,110,111,.1)),(row(T+100,99,101),row(END+1001,110,111))]:
            r=roundtrip(event(),cap(*rows));self.assertIn('UNRESOLVED',r['status']);self.assertIsNone(r['net_pnl_usd']);self.assertIsNone(r['net_return'])
    def test_first_snapshot_not_best_future_price(self):
        r=roundtrip(event(),cap(row(T+100,99,101),row(T+200,95,96),row(END+100,110,111),row(END+200,120,121)))
        self.assertEqual(r['entry']['vwap'],101);self.assertEqual(r['exit']['vwap'],110)
    def test_wrong_market_stale_crossed_and_duplicate_receipts(self):
        for rows in [(row(T,99,101,coin='ETH'),),(row(T,101,100),),(row(T,99,101,event_time=T-21000),),(row(T,99,101),row(T,99,101))]:
            with self.assertRaises(ValueError):parse_capture(cap(*rows),'BTC')
    def test_observation_identity(self):
        e=event();self.assertEqual(observation({'runs':[{'observations':[e]}]},'setup')['entry'],100)
        with self.assertRaises(ValueError):observation({'runs':[{'observations':[e,{**e,'entry':101}]}]},'setup')
        with self.assertRaises(ValueError):observation({'runs':[{'events':[]}]},'setup')
    def test_invalid_config(self):
        for kwargs in [{'notional':True},{'latency_ms':True},{'fee_bps':float('nan')},{'max_delay_ms':10001}]:
            with self.assertRaises(ValueError):roundtrip(event(),cap(row(T+100,99,101)),**kwargs)

    def test_capture_bound_and_receipt_time(self):
        times=iter([T,T+500]);calls=[]
        def fetch(c):calls.append(c);return row(T,99,101)['book']
        data=capture_books('BTC',2,500,fetch=fetch,clock=lambda:next(times),pause=lambda x:self.assertEqual(x,.5))
        self.assertEqual(calls,['BTC','BTC']);self.assertEqual([b.ts for b in parse_capture(data,'BTC')],[T,T+500])
        for count,period in [(0,500),(3601,500),(2,1),(True,500)]:
            with self.assertRaises(ValueError):capture_books('BTC',count,period,fetch=fetch)
    def test_capture_wrong_market_and_clock_fail_closed(self):
        with self.assertRaises(ValueError):capture_books('BTC',1,500,fetch=lambda c:row(T,99,101,coin='ETH')['book'],clock=lambda:T)
        with self.assertRaises(ValueError):capture_books('BTC',2,500,fetch=lambda c:row(T,99,101)['book'],clock=lambda:T,pause=lambda s:None)

    def test_observed_threshold_order_and_next_snapshot_fill_long_short(self):
        for d,stop,target,trigger_bid,trigger_ask,exit_bid,exit_ask,expected in [
            ('long',98,105,106,107,107,108,107),('short',105,95,93,94,92,93,93)]:
            e={**event(d),'stop':stop,'target':target}
            r=roundtrip(e,cap(row(T+100,99,101),row(T+500,trigger_bid,trigger_ask),row(T+600,exit_bid,exit_ask),row(T+700,50,51)),exit_policy='observed-thresholds')
            self.assertEqual(r['exit_reason'],'observed target');self.assertEqual(r['trigger_snapshot_ts'],T+500)
            self.assertEqual(r['exit']['snapshot_ts'],T+600);self.assertEqual(r['exit']['vwap'],expected)
            self.assertGreater(r['net_pnl_usd'],0)
    def test_stop_precedes_later_target_and_no_same_snapshot_reuse(self):
        e={**event(),'stop':98,'target':105}
        r=roundtrip(e,cap(row(T+100,99,101),row(T+500,97,98),row(T+600,96,97),row(T+700,110,111)),latency_ms=0,exit_policy='observed-thresholds')
        self.assertEqual(r['exit_reason'],'observed stop');self.assertEqual(r['exit']['snapshot_ts'],T+600);self.assertLess(r['net_pnl_usd'],0)
    def test_threshold_missing_stale_or_partial_coverage_is_unresolved(self):
        e={**event(),'stop':98,'target':105}
        for rows in [(row(T+100,99,101),row(T+3000,110,111)),(row(T+100,99,101),row(T+500,110,111,.01)),(row(T+100,99,101),row(T+500,110,111),row(T+3000,111,112)),(row(T+100,99,101),row(T+500,110,111,event_time=T-3000))]:
            r=roundtrip(e,cap(*rows),exit_policy='observed-thresholds');self.assertIn('UNRESOLVED',r['status']);self.assertIsNone(r['net_pnl_usd'])
    def test_threshold_horizon_requires_contiguous_sampled_coverage(self):
        e={**event(),'stop':90,'target':120}
        rows=[row(t,99,101) for t in range(T+100,END+1001,500)]
        r=roundtrip(e,cap(*rows),exit_policy='observed-thresholds')
        self.assertEqual(r['exit_reason'],'fixed horizon');self.assertIsNone(r['trigger_snapshot_ts']);self.assertLess(r['net_pnl_usd'],0)
        with self.assertRaises(ValueError):roundtrip({**e,'stop':110},cap(*rows),exit_policy='observed-thresholds')

    def test_fixed_horizon_rejects_stale_source_at_both_legs(self):
        for rows in [(row(T+100,99,101,event_time=T-2001),row(END+100,110,111)),(row(T+100,99,101),row(END+100,110,111,event_time=END-2001))]:
            r=roundtrip(event(),cap(*rows));self.assertIn('stale source',r['status']);self.assertIsNone(r['net_pnl_usd'])
    def test_funding_exclusion_explicit_at_hour_boundary(self):
        start=T//3600000*3600000+59*60000;end=(start//60000+1)*60000+300000
        r=roundtrip({**event(),'firstSeen':start},cap(row(start+100,99,101),row(end+100,110,111)))
        self.assertTrue(r['funding_excluded']);self.assertTrue(r['funding_boundary_crossed'])
        self.assertEqual(r['net_pnl_usd'],r['net_pnl_excluding_funding_usd'])

    def test_threshold_intermediate_snapshot_respects_independent_source_age_limit(self):
        e={**event(),'stop':98,'target':105}
        rows=[row(T+100,99,101),row(T+500,110,111,event_time=T-1000),row(T+600,111,112)]
        r=roundtrip(e,cap(*rows),exit_policy='observed-thresholds',max_gap_ms=3000,max_source_age_ms=1000)
        self.assertIn('UNRESOLVED THRESHOLD ORDER',r['status']);self.assertIsNone(r['net_pnl_usd'])
