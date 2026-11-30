import json
from pathlib import Path
import tempfile
import unittest
from research_server import status_payload
class ServerTests(unittest.TestCase):
    def test_fresh_public_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'status.json';x={'schema':1,'status':'shadow research only','checked_at_ms':1000,'market':'BTC','interval':'5m','model_id':'a'*64,'inference':{'private_key':'nested'},'validation':{'private_key':'nested'},'private_key':'do not publish'};p.write_text(json.dumps(x))
            r=status_payload(p,1100);self.assertEqual(r['status'],'shadow research only');self.assertNotIn('private_key',r);self.assertNotIn('private_key',r['inference']);self.assertNotIn('private_key',r['validation'])
            self.assertEqual(status_payload(p,122000)['status'],'unavailable')
    def test_malformed_and_future(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'status.json'
            self.assertEqual(status_payload(p,1000)['status'],'unavailable')
            p.write_text('{');self.assertEqual(status_payload(p,1000)['status'],'unavailable')
            p.write_text(json.dumps({'schema':1,'status':'shadow research only','checked_at_ms':1001}))
            self.assertEqual(status_payload(p,1000)['status'],'unavailable')
