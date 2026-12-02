import unittest
from forward_protocol import register,evaluate,DAY_MS,MIN_COVERAGE
from prospective_review import ARTIFACTS
T=1800000000000
SHA='a'*40
def review(cutoff):
    return {'as_of_ms':cutoff,'interval':'5m','market':'BTC','model_id':'b'*64,'file_sha256':{n:'c'*64 for n in ARTIFACTS}}
class ProtocolTests(unittest.TestCase):
    def test_start_is_future_and_incomplete_cannot_pass(self):
        p=register(review(T),SHA,T)
        self.assertGreater(p['start_closed_ms'],T)
        q=evaluate(p,review(T),[],T)
        self.assertFalse(q['internal_review_gate_pass'])
        self.assertIn('window-not-mature',q['failures'])
        self.assertFalse(q['independent_acceptance'])
    def test_fixed_window_full_coverage_without_trade_signal(self):
        p=register(review(T),SHA,T);step=300000;end=p['end_exclusive_ms']
        rows=[(s,s+step,s+1,.5,.5,.75,10,0.) for s in range(p['start_closed_ms'],end,step)]
        q=evaluate(p,review(end),rows,end)
        self.assertEqual(q['resolved_coverage'],1)
        self.assertTrue(q['window_complete'])
        self.assertIn('long-research-gate',q['failures'])
        self.assertIn('short-research-gate',q['failures'])
        self.assertFalse(q['internal_review_gate_pass'])
    def test_no_retroactive_policy_or_model_change(self):
        p=register(review(T),SHA,T)
        for bad in [{**p,'minimum_resolved_coverage':.1},{**p,'start_closed_ms':T},{**p,'source_sha':'main'}]:
            with self.assertRaises(ValueError):evaluate(bad,review(T),[],T)
        with self.assertRaises(ValueError):evaluate(p,{**review(T),'model_id':'d'*64},[],T)
        with self.assertRaises(ValueError):register(review(T-600001),SHA,T)
    def test_invalid_or_unmatured_labels_refused(self):
        p=register(review(T),SHA,T);s=p['start_closed_ms'];step=300000
        with self.assertRaises(ValueError):evaluate(p,review(s+1),[(s,s+step,s+1,.8,.5,.75,10,.02)],s+1)
        with self.assertRaises(ValueError):evaluate(p,review(s+step),[(s,s+step,s+step,.8,.5,.75,10,.02)],s+step)
if __name__=='__main__':unittest.main()
