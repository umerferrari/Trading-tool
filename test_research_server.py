import json
from pathlib import Path
import tempfile
import unittest
from research_server import status_payload
class ServerTests(unittest.TestCase):
    def test_fresh_public_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'status.json';x={'schema':1,'status':'shadow research only','checked_at_ms':1000,'market':'BTC','interval':'5m','model_id':'a'*64,'inference':{'private_key':'nested'},'validation':{'private_key':'nested'},'private_key':'do not publish'};p.write_text(json.dumps(x))
            r=status_payload(p,1100);self.assertEqual(r['status'],'shadow research only');self.assertNotIn('private_key',r);self.assertIsNone(r['inference']);self.assertNotIn('private_key',r['validation'])
            self.assertEqual(status_payload(p,122000)['status'],'unavailable')
    def test_quality_projection_rejects_invalid_values_and_private_fields(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'status.json'
            p.write_text(json.dumps({'schema':1,'status':'shadow research only','checked_at_ms':1000,'market':'BTC','interval':'5m','model_id':'a'*64,'validation':{'quality':{'expected_matured':3,'resolved_coverage':.5,'expired_unresolved':1,'current_pending':True,'missing_prediction_windows':-1,'generation_lag_p95_ms':8,'private':'never expose'}}}))
            q=status_payload(p,1100)['validation']['quality']
            self.assertEqual(q['resolved_coverage'],.5)
            self.assertEqual(q['expired_unresolved'],1)
            self.assertIsNone(q['current_pending'])
            self.assertIsNone(q['missing_prediction_windows'])
            self.assertNotIn('private',q)
    def test_malformed_and_future(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'status.json'
            self.assertEqual(status_payload(p,1000)['status'],'unavailable')
            p.write_text('{');self.assertEqual(status_payload(p,1000)['status'],'unavailable')
            p.write_text(json.dumps({'schema':1,'status':'shadow research only','checked_at_ms':1001}))
            self.assertEqual(status_payload(p,1000)['status'],'unavailable')

    def test_explanation_projection_rejects_invalid_sums_and_strips_private_fields(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'status.json'
            model={'margin':.1,'bias':.1,'contributions':[0.,0.,0.,0.],'private':'hidden'}
            e={'method':'native_tree_raw_margin','values':[0.,0.,.01,0.],'xgboost':model,'lightgbm':model,'private':'hidden'}
            x={'schema':1,'status':'shadow research only','checked_at_ms':61000,'market':'BTC','interval':'1m','model_id':'a'*64,'inference':{'closed_at_ms':60000,'target_close_ms':120000,'generated_at_ms':60001,'probability_up':.6,'explanation':e}}
            p.write_text(json.dumps(x));r=status_payload(p,61100)['inference']['explanation']
            self.assertNotIn('private',r);self.assertNotIn('private',r['xgboost'])
            model['margin']=10.;p.write_text(json.dumps(x));self.assertIsNone(status_payload(p,61100)['inference']['explanation'])

    def test_api_does_not_publish_expired_or_malformed_current_prediction(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'status.json'
            valid={'closed_at_ms':60000,'target_close_ms':120000,'generated_at_ms':60001,'probability_up':.6}
            base={'schema':1,'status':'shadow research only','checked_at_ms':61000,'market':'BTC','interval':'1m','model_id':'a'*64}
            path.write_text(json.dumps({**base,'inference':valid}))
            self.assertEqual(status_payload(path,61100)['inference']['probability_up'],.6)
            self.assertIsNone(status_payload(path,120000)['inference'])
            for patch in [{'target_close_ms':180000},{'generated_at_ms':62000},{'probability_up':True},{'closed_at_ms':60001},{'probability_up':1.1}]:
                path.write_text(json.dumps({**base,'inference':{**valid,**patch}}))
                self.assertIsNone(status_payload(path,61100)['inference'])
