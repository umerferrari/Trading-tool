import fcntl
import math
import tempfile
import unittest
from pathlib import Path
from continuous import Worker
from research_bundle import create_bundle, restore_bundle

class BundleTests(unittest.TestCase):
    def test_real_frozen_model_restore_and_tamper_rejection(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);src=root/'original';bundle=root/'backup';restored=root/'recovered'
            step=60000;now=[500*step+1000]
            history=[(i*step,100*math.exp(.0002*i+.01*math.sin(i/7)+.003*math.sin(i/2))) for i in range(1,502)]
            def fetch(c,i,count,t):return [r for r in history if r[0]<=t//step*step][-500:]
            w=Worker(src,'BTC','1m',fetch,lambda:now[0]);first=w.cycle()
            with (src/'worker.lock').open('a') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                with self.assertRaises(BlockingIOError):create_bundle(src,bundle)
            info=create_bundle(src,bundle)
            self.assertEqual(info['identity']['model_id'],first['model_id'])
            self.assertEqual(info['identity']['predictions'],1)
            self.assertFalse((bundle/'status.json').exists())
            self.assertEqual(restore_bundle(bundle,restored),info['identity'])
            self.assertFalse((restored/'status.json').exists())
            now[0]+=step
            second=Worker(restored,'BTC','1m',fetch,lambda:now[0]).cycle()
            self.assertEqual(second['model_id'],first['model_id'])
            self.assertEqual(second['validation']['resolved'],1)
            with self.assertRaises(FileExistsError):restore_bundle(bundle,restored)
            (bundle/'candidate'/'calibration.json').write_text('{}')
            with self.assertRaises(ValueError):restore_bundle(bundle,root/'bad')
            self.assertFalse((root/'bad').exists())
