import tempfile
from pathlib import Path
import unittest
from host_monitor import observe,Monitor

T=1800000000000
def payload(t=T):
    return {'schema':1,'checked_at_ms':t,'research':{'schema':1,'status':'shadow research only','checked_at_ms':t,'market':'BTC','interval':'1m','model_id':'a'*64,'inference':{'closed_at_ms':t//60000*60000,'target_close_ms':t//60000*60000+60000,'generated_at_ms':t,'probability_up':.6}},
            'backend_paper':{'schema':1,'mode':'backend sampled-mid paper only','status':'available','checked_at_ms':t,'sample_at_ms':t,'equity':10000.,'enabled':False,'halted':False}}
def sample(t=T,data=None):
    return observe(8766,'BTC','1m',fetch=lambda port:payload(t) if data is None else data,clock=lambda:t)
class MonitorTests(unittest.TestCase):
    def test_local_health_projection_no_arbitrary_fields(self):
        data=payload();data['research']['private']='never copy';r=sample(data=data)
        self.assertTrue(r['current_prediction']);self.assertEqual(r['research_state'],'healthy heartbeat');self.assertEqual(r['paper_state'],'paused paper');self.assertNotIn('private',str(r))
    def test_stale_mismatch_and_unreachable_fail_closed(self):
        d=payload();d['research']['market']='ETH';self.assertEqual(sample(data=d)['research_state'],'binding mismatch')
        d=payload();d['backend_paper']['sample_at_ms']=T-15000;self.assertEqual(sample(data=d)['paper_state'],'unavailable')
        d=payload();d['research']['inference']['probability_up']=True;self.assertFalse(sample(data=d)['current_prediction'])
        d=payload();d['checked_at_ms']=T+1;self.assertFalse(sample(data=d)['endpoint_reachable'])
        r=observe(8766,'BTC','1m',fetch=lambda p:(_ for _ in ()).throw(OSError()),clock=lambda:T);self.assertFalse(r['endpoint_reachable'])
    def test_retention_gap_and_restart_preserve_outage_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'monitor.sqlite';m=Monitor(path,'BTC','1m',5,3)
            for i in (0,5000,10000,30000):m.append(sample(T+i))
            r=Monitor(path,'BTC','1m',5,3).summary(T+30001)
            self.assertEqual(r['retained_samples'],3);self.assertEqual(r['evicted_samples'],1);self.assertEqual(r['gaps_over_two_periods'],1);self.assertFalse(r['monitor_stale'])
            self.assertTrue(m.summary(T+45000)['monitor_stale'])
            with self.assertRaises(ValueError):m.append(sample(T+30000))
            with self.assertRaises(ValueError):Monitor(path,'ETH','1m',5,3)
    def test_reject_contradictory_or_unprojected_samples(self):
        with tempfile.TemporaryDirectory() as d:
            m=Monitor(Path(d)/'m','BTC','1m')
            for patch in [{'endpoint_reachable':False},{'model_id':None},{'private':'secret'},{'paper_age_ms':None}]:
                with self.assertRaises(ValueError):m.append({**sample(),**patch})
            self.assertEqual(m.summary(T)['retained_samples'],0)
