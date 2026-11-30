import math
import tempfile
import unittest
from pathlib import Path
from research import examples, fit, walk_forward, evaluate, read_csv


def series(n=400):
    return [100*math.exp(.0002*i+.01*math.sin(i/7)+.003*math.sin(i/2)) for i in range(n)]


class ResearchTests(unittest.TestCase):
    def test_features_no_future(self):
        p=series(); a=examples(p); p[100]*=2; b=examples(p)
        self.assertEqual(a[79].features,b[79].features)
        self.assertNotEqual(a[79].change,b[79].change)

    def test_purge_and_disjoint_test(self):
        seen=set()
        for a,b in walk_forward(examples(series())):
            self.assertLess(a[-1].index+1,b[0].index)
            self.assertFalse(seen.intersection(r.index for r in b))
            seen.update(r.index for r in b)
        self.assertTrue(seen)

    def test_model_contribution_reconstruction(self):
        a=examples(series())[:120]; model=fit(a); x=a[0].features
        p=model.predict(x)
        self.assertTrue(0<p<1)
        self.assertAlmostEqual(math.log(p/(1-p)),model.intercept+sum(model.contributions(x)))

    def test_determinism(self):
        self.assertEqual(evaluate(series()),evaluate(series()))

    def test_cost_reduces_net(self):
        a=evaluate(series(),cost_bps=0)['metrics']; b=evaluate(series(),cost_bps=12)['metrics']
        self.assertGreater(a['round_trips'],0)
        self.assertEqual(a['round_trips'],b['round_trips'])
        self.assertAlmostEqual(a['net_per_unit_starting_notional']-b['net_per_unit_starting_notional'],a['round_trips']*.0012)

    def test_insufficient_data(self):
        self.assertIsNone(evaluate(series(50))['metrics'])
        self.assertIsNone(evaluate([100.]*400)['metrics'])

    def test_invalid_input(self):
        for p in [0.,float('nan'),float('inf')]:
            with self.assertRaises(ValueError): examples([100.,p])
        with self.assertRaises(ValueError): evaluate(series(),cost_bps=-1)
        with self.assertRaises(ValueError): list(walk_forward(examples(series()),embargo=0))

    def test_csv(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'prices.csv'; p.write_text('timestamp,price\n1,100\n2,101\n')
            self.assertEqual(read_csv(p),[100,101])
            p.write_text('timestamp,price\n1,100\n1,101\n')
            with self.assertRaises(ValueError): read_csv(p)

    def test_metrics_bounded(self):
        a=evaluate(series())['metrics']; self.assertTrue(0<=a['brier']<=1); self.assertTrue(0<=a['direction_accuracy']<=1)


if __name__=='__main__': unittest.main()
