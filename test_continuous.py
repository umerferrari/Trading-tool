import math
import sqlite3
import tempfile
import unittest
from pathlib import Path
from continuous import Ledger,Worker

STEP=60000;MID='a'*64
class LedgerTests(unittest.TestCase):
    def test_prospective_once_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'ledger.sqlite';a=Ledger(p,'BTC','1m');a.record(STEP,STEP+1,MID,100,.8,.5,.6,12)
            with self.assertRaises(sqlite3.IntegrityError):a.record(STEP,STEP+2,MID,100,.7,.5,.6,12)
            b=Ledger(p,'BTC','1m');b.resolve([(STEP,100),(2*STEP,101)]);b.resolve([(STEP,100),(2*STEP,101)])
            r=b.summary(MID);self.assertEqual(r['resolved'],1);self.assertEqual(r['unresolved'],0);self.assertAlmostEqual(r['net_fixed_notional'],.0088);self.assertFalse(r['automatic_promotion']);self.assertFalse(r['review_gates']['minimum_200_resolved'])
    def test_no_late_predictions(self):
        with tempfile.TemporaryDirectory() as d:
            a=Ledger(Path(d)/'l','BTC','1m')
            for now in (STEP-1,2*STEP):
                with self.assertRaises(ValueError):a.record(STEP,now,MID,100,.7,.5,.6,12)
    def test_missing_and_revised_history(self):
        with tempfile.TemporaryDirectory() as d:
            a=Ledger(Path(d)/'l','BTC','1m');a.record(STEP,STEP,MID,100,.7,.5,.6,12);a.resolve([(3*STEP,102)]);self.assertEqual(a.summary(MID)['unresolved'],1)
            with self.assertRaises(ValueError):a.resolve([(STEP,99),(2*STEP,101)])
    def test_coverage_counts_current_pending_and_expired_separately(self):
        with tempfile.TemporaryDirectory() as d:
            a=Ledger(Path(d)/'l','BTC','1m')
            a.record(STEP,STEP+1,MID,100,.7,.5,.6,12)
            a.record(2*STEP,2*STEP+1,MID,101,.7,.5,.6,12)
            a.resolve([(STEP,100),(2*STEP,101)])
            r=a.summary(MID,2*STEP+2)
            self.assertTrue(r['review_gates']['no_expired_unresolved_targets'])
            self.assertTrue(r['review_gates']['complete_matured_coverage'])
            self.assertEqual(r['quality']['current_pending'],1)
            r=a.summary(MID,4*STEP)
            self.assertFalse(r['review_gates']['no_expired_unresolved_targets'])
            self.assertEqual(r['quality']['missing_prediction_windows'],1)
            self.assertFalse(r['automatic_promotion'])
    def test_market_binding(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'l';Ledger(p,'BTC','1m')
            with self.assertRaises(ValueError):Ledger(p,'ETH','1m')
    def test_frozen_real_models_and_forward_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            now=[500*STEP+1000];history=[(i*STEP,100*math.exp(.0002*i+.01*math.sin(i/7)+.003*math.sin(i/2))) for i in range(1,502)]
            def fetch(c,i,count,t):return [r for r in history if r[0]<=t//STEP*STEP][-500:]
            w=Worker(d,'BTC','1m',fetch,lambda:now[0]);first=w.cycle();self.assertIsNotNone(first['inference']);self.assertEqual(first['validation']['unresolved'],1);explanation=first['inference']['explanation'];self.assertIsNotNone(explanation);self.assertEqual(w.cycle()['inference']['explanation'],explanation);self.assertEqual(Worker(d,'BTC','1m',fetch,lambda:now[0]).cycle()['inference']['explanation'],explanation)
            now[0]+=STEP;w=Worker(d,'BTC','1m',fetch,lambda:now[0]);second=w.cycle();self.assertEqual(first['model_id'],second['model_id']);self.assertEqual(second['validation']['resolved'],1);self.assertEqual(second['validation']['unresolved'],1)
            (Path(d)/'candidate'/'calibration.json').write_text('{}');self.assertEqual(w.attempt()['status'],'unavailable');w=Worker(d,'BTC','1m',fetch,lambda:now[0]);self.assertEqual(w.attempt()['status'],'unavailable')
    def test_explanation_is_atomic_bound_and_validated(self):
        from model_explanation import validate_explanation
        valid={'method':'native_tree_raw_margin','values':[.1,.2,.3,.4],'xgboost':{'margin':1.,'bias':0.,'contributions':[1.,0.,0.,0.]},'lightgbm':{'margin':-1.,'bias':0.,'contributions':[-1.,0.,0.,0.]}}
        with tempfile.TemporaryDirectory() as d:
            ledger=Ledger(Path(d)/'ledger.sqlite','BTC','1m')
            bad={**valid,'xgboost':{**valid['xgboost'],'margin':2.}}
            self.assertIsNone(validate_explanation(bad))
            with self.assertRaises(ValueError):ledger.record(STEP,STEP+1,MID,100,.7,.5,.6,12,bad)
            self.assertFalse(ledger.has(STEP))
            ledger.record(STEP,STEP+1,MID,100,.7,.5,.6,12,valid)
            self.assertEqual(ledger.explanation(STEP,MID),valid)
            self.assertIsNone(ledger.explanation(STEP,'b'*64))
    def test_failure_is_not_fake_inference(self):
        with tempfile.TemporaryDirectory() as d:
            w=Worker(d,fetch=lambda *args:[],clock=lambda:500*STEP);r=w.attempt();self.assertEqual(r['status'],'unavailable');self.assertIsNone(r['inference'])
    def test_resolved_history_revision_is_not_silently_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            a=Ledger(Path(d)/'l','BTC','1m');a.record(STEP,STEP,MID,100,.7,.5,.6,12)
            a.resolve([(STEP,100),(2*STEP,101)])
            with self.assertRaises(ValueError):a.resolve([(STEP,100),(2*STEP,102)])
            with self.assertRaises(ValueError):a.resolve([(STEP,100),(STEP,101)])
            self.assertAlmostEqual(a.summary(MID)['net_fixed_notional'],.0088)
    def test_strict_record_types_and_model_hash(self):
        with tempfile.TemporaryDirectory() as d:
            a=Ledger(Path(d)/'l','BTC','1m')
            for args in [(float(STEP),STEP,MID,100,.7,.5,.6,12),(STEP,STEP,'x'*64,100,.7,.5,.6,12),(STEP,STEP,MID,True,.7,.5,.6,12),(STEP,STEP,MID,100,True,.5,.6,12)]:
                with self.assertRaises(ValueError):a.record(*args)
            self.assertFalse(a.has(STEP))
if __name__=='__main__':unittest.main()
