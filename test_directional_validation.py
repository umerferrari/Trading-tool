import unittest
from directional_validation import direction_report
class DirectionTests(unittest.TestCase):
    def test_side_separation_and_costs(self):
        r=direction_report([(.8,.5,.6,10,.02),(.2,.5,.6,10,-.01),(.5,.5,.6,10,.03)])
        self.assertEqual(r['long']['trades'],1);self.assertEqual(r['short']['trades'],1)
        self.assertAlmostEqual(r['long']['net_fixed_notional'],.019)
        self.assertAlmostEqual(r['short']['net_fixed_notional'],.009)
        self.assertFalse(r['short']['research_review_gate'])
    def test_loss_and_abstention(self):
        r=direction_report([(.8,.5,.6,10,-.001)]*120)
        self.assertFalse(r['long']['research_review_gate']);self.assertEqual(r['short']['trades'],0)
        self.assertLess(r['long']['mean_per_observation_lower95'],0)
    def test_reject_invalid_data(self):
        with self.assertRaises(ValueError):direction_report([(.8,.5,.6,10,float('nan'))])
