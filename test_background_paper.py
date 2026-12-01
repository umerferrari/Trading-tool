import json
import tempfile
import time
import unittest
from pathlib import Path
from app import BASE
from background_paper import BackgroundPaper, writer_lock

class BackgroundTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
        self.now=time.time()-1
        self.prices=BASE.copy()
    def worker(self):
        return BackgroundPaper(self.root,lambda:self.prices.copy(),lambda:self.now)
    def test_paused_default_and_persistent_background_entries(self):
        w=self.worker();r=w.cycle();self.assertFalse(r['enabled'])
        self.assertEqual(r['position_count'],0)
        for i in range(1,35):
            self.now+=.01
            self.prices={s:v*(1+i*.002) for s,v in BASE.items()}
            r=w.cycle(enable=True)
        self.assertTrue(r['enabled']);self.assertGreater(r['position_count'],0)
        recovered=self.worker();self.assertFalse(recovered.desk.enabled)
        self.assertEqual(recovered.desk.positions,w.desk.positions)
        self.now+=.1
        r=recovered.cycle();self.assertFalse(r['enabled'])
        self.assertEqual(json.loads((self.root/'status.json').read_text()),r)
    def test_failure_hides_equity_and_stays_paused(self):
        w=self.worker();self.assertTrue(w.cycle(enable=True)['enabled'])
        w.fetch=lambda: (_ for _ in ()).throw(OSError('network'))
        r=w.cycle(enable=True);self.assertIsNone(r['equity']);self.assertFalse(r['enabled'])
        w.fetch=lambda:self.prices.copy();self.now+=.1
        self.assertFalse(w.cycle(enable=True)['enabled'])
    def test_single_writer(self):
        with writer_lock(self.root):
            with self.assertRaises(BlockingIOError):
                with writer_lock(self.root):pass
