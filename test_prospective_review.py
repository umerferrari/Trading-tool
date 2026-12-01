import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from continuous import Ledger
from prospective_review import export_review,verify_review
T=1800000000000
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def fixture(root):
    root.mkdir();c=root/'candidate';c.mkdir()
    for name in ('xgboost.json','lightgbm.txt','calibration.json'):(c/name).write_text('fixture only '+name)
    report={'threshold':.6,'cost_bps':12,'artifacts':{n:digest(c/n) for n in ('xgboost.json','lightgbm.txt','calibration.json')}}
    (c/'report.json').write_text(json.dumps(report))
    (c/'binding.json').write_text(json.dumps({'coin':'BTC','interval':'1m','trained_through':T,'baseline':.5,'report_sha256':digest(c/'report.json')}))
    model=digest(c/'binding.json')
    l=Ledger(root/'ledger.sqlite3','BTC','1m');l.record(T,T+1,model,100,.7,.5,.6,12);l.resolve([(T,100),(T+60000,101)])
    return l,model
class ReviewTests(unittest.TestCase):
    def test_roundtrip_snapshot_and_frozen_policy(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'root';out=Path(d)/'review';ledger,mid=fixture(root)
            r=export_review(root,out,clock=lambda:T+60001)
            self.assertEqual(r,verify_review(out));self.assertEqual(r['coverage']['resolved'],1);self.assertEqual(r['model_id'],mid)
            self.assertFalse(r['automatic_promotion']);self.assertFalse(r['independent_acceptance'])
            ledger.record(T+60000,T+60001,mid,101,.3,.5,.6,12)
            self.assertEqual(verify_review(out)['prediction_count'],1)
            with self.assertRaises(FileExistsError):export_review(root,out)
    def test_tampered_artifact_or_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'root';out=Path(d)/'review';fixture(root);export_review(root,out,clock=lambda:T+60001)
            (out/'xgboost.json').write_text('tampered')
            with self.assertRaises(ValueError):verify_review(out)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'root';out=Path(d)/'review';fixture(root);export_review(root,out,clock=lambda:T+60001)
            p=out/'manifest.json';r=json.loads(p.read_text());r['independent_acceptance']=True;p.write_text(json.dumps(r))
            with self.assertRaises(ValueError):verify_review(out)
    def test_wrong_policy_cannot_be_exported(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'root';out=Path(d)/'review';fixture(root)
            with sqlite3.connect(root/'ledger.sqlite3') as db:db.execute('UPDATE predictions SET cost=0')
            with self.assertRaises(ValueError):export_review(root,out,clock=lambda:T+60001)
            self.assertFalse(out.exists())
