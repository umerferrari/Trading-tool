import tempfile
import unittest
from pathlib import Path
import numpy as np
from advanced import probability_scores, split_rows, outcome, run_research, save_candidate, optimize_portfolio, read_regular_csv
from research import examples
from book_replay import Book, replay_order


def prices():
    r=np.random.default_rng(91); return (100*np.exp(np.cumsum(r.normal(0,.004,500)))).tolist()


class AdvancedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.report,cls.models,cls.cal=run_research(prices())
    def test_splits_purged(self):
        s=split_rows(examples(prices()))
        for a,b in zip(s,s[1:]): self.assertLess(a[-1].index+1,b[0].index)
    def test_small_data(self):
        with self.assertRaises(ValueError): run_research([100]*100)
    def test_constant_data(self):
        with self.assertRaises(ValueError): run_research([100]*500)
    def test_scores(self):
        self.assertEqual(probability_scores([0,1],[0,1])['brier'],0)
        self.assertEqual(probability_scores([0,1],[0,1])['ece'],0)
        with self.assertRaises(ValueError): probability_scores([1.1],[1])
    def test_cost(self):
        self.assertAlmostEqual(outcome([.8,.2],[.01,-.01],.6,10)['net_fixed_notional'],.018)
    def test_report(self):
        self.assertEqual(self.report['status'],'candidate only / no automatic promotion'); self.assertEqual(self.report['models'],['XGBoost','LightGBM'])
        self.assertGreater(self.report['scores']['calibrated']['n'],0)
    def test_holdout_isolation(self):
        p=prices(); p[-15:]=[v*1.3 for v in p[-15:]]
        r,_,_=run_research(p)
        self.assertEqual(self.report['validation_grid'],r['validation_grid']);self.assertEqual(self.report['threshold'],r['threshold'])
    def test_registry(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'candidate'; r=save_candidate(p,self.report,self.models,self.cal)
            self.assertEqual(len(r['artifacts']),3);self.assertTrue((p/'report.json').exists())
            with self.assertRaises(FileExistsError): save_candidate(p,self.report,self.models,self.cal)
    def test_portfolio(self):
        a=np.random.default_rng(2).normal(0,.01,(100,3)); r=optimize_portfolio(a)
        self.assertAlmostEqual(sum(r['weights']),.8); self.assertTrue(all(0<=w<=.40000001 for w in r['weights'])); self.assertAlmostEqual(r['cash'],.2)
    def test_portfolio_infeasible(self):
        with self.assertRaises(ValueError): optimize_portfolio(np.ones((40,2)),cap=.2)
    def test_depth_replay(self):
        books=[Book(100,((99,3),),((101,1),(102,2))),Book(200,((98,3),),((102,1),(103,2)))]
        r=replay_order(books,100,'buy',2,latency_ms=100);self.assertEqual(r['snapshot_ts'],200);self.assertAlmostEqual(r['vwap'],102.5);self.assertAlmostEqual(r['fee'],.1025)
        r=replay_order(books,100,'sell',4,latency_ms=100);self.assertEqual(r['status'],'partial');self.assertEqual(r['remaining'],1)
    def test_replay_no_future_within_limit(self):
        self.assertEqual(replay_order([Book(2000,((99,1),),((101,1),))],0,'buy',1)['filled'],0)
    def test_crossed_book(self):
        with self.assertRaises(ValueError): Book(1,((101,1),),((100,1),))
    def test_replay_out_of_order(self):
        b=Book(1,((99,1),),((101,1),))
        with self.assertRaises(ValueError): replay_order([b,b],0,'buy',1)


class CycleTests(unittest.TestCase):
    def test_frozen_shadow_and_tamper(self):
        from research_cycle import forward_check
        p=prices(); report,models,cal=run_research(p)
        extended=p+[p[-1]*(1+i*.0001) for i in range(1,31)]
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'candidate';save_candidate(path,report,models,cal)
            result=forward_check(path,extended);self.assertTrue(result['never_promotes']);self.assertEqual(result['scores']['n'],29)
            with self.assertRaises(ValueError): forward_check(path,[p[0]*2]+extended[1:])
            (path/'calibration.json').write_text('{}')
            with self.assertRaises(ValueError): forward_check(path,extended)
    def test_regular_csv(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.csv";p.write_text("timestamp,price\n1,100\n2,101\n4,100\n")
            with self.assertRaises(ValueError): read_regular_csv(p)
            p.write_text("timestamp,price\n1,100\n2,101\n3,100\n");self.assertEqual(read_regular_csv(p),[100,101,100])
    def test_testnet_fixture(self):
        from testnet_probe import validate
        self.assertTrue(validate({'BTC':'100'})['testnet_read_only'])
        for x in ({},{'BTC':'NaN'},{'BTC':0}):
            with self.assertRaises(ValueError): validate(x)

if __name__=='__main__': unittest.main()
