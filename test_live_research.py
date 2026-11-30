import math
import unittest
from live_research import latest_features,snapshot
from research import examples

class LiveResearchTests(unittest.TestCase):
    def test_features_match_training(self):
        prices=[100+math.sin(i/2)+i*.01 for i in range(50)]
        self.assertEqual(latest_features(prices[:-1]),examples(prices)[-1].features)
    def test_reject_stale_and_missing(self):
        for rows in ([(60000,100)]*300,[(60000*i,100) for i in range(1,301)]):
            with self.assertRaises(ValueError):snapshot(rows,'BTC','1m',60000*302)
    def test_actual_models_unlabeled_target(self):
        rows=[(60000*i,100*math.exp(.0002*i+.01*math.sin(i/7)+.003*math.sin(i/2))) for i in range(1,501)]
        a,r,_,_=snapshot(rows,'BTC','1m',rows[-1][0]+1000)
        self.assertEqual(a['target_close_ms'],rows[-1][0]+60000)
        self.assertTrue(0<=a['probability_up']<=1)
        self.assertEqual(a['data_sha256'],r['data_sha256'])
        self.assertIn('never executes',a['status'])
if __name__=='__main__':unittest.main()
