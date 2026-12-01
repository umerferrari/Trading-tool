import json
from pathlib import Path
import tempfile
import unittest
from research_server import paper_payload

class BackendStateTests(unittest.TestCase):
    def test_projection_and_expiry(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'status.json';now=1800000000000
            x={'schema':1,'mode':'backend sampled-mid paper only','status':'available','checked_at_ms':now,'sample_at_ms':now-1000,'enabled':False,'halted':False,'equity':10000,'position_count':0,'closed_retained':0,'private':'never expose'}
            p.write_text(json.dumps(x))
            r=paper_payload(p,now);self.assertEqual(r['equity'],10000);self.assertNotIn('private',r)
            self.assertIsNone(paper_payload(p,now+15000)['equity'])
            for key,value in [('enabled','yes'),('position_count',4),('equity',float('inf')),('sample_at_ms',now+1)]:
                p.write_text(json.dumps({**x,key:value}));self.assertEqual(paper_payload(p,now)['status'],'unavailable')
    def test_missing_or_bad(self):
        self.assertEqual(paper_payload(None)['status'],'unavailable')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad';p.write_text('[]');self.assertEqual(paper_payload(p)['status'],'unavailable')
