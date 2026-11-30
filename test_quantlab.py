import math
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from app import BASE, Desk, self_test
from quantlab import PersistentDesk, Store, kalman, replay, sample_features


class LabTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'test.sqlite3'

    def test_v01(self):
        self_test()

    def test_constant_filter(self):
        self.assertTrue(all(math.isclose(v, 100) for v in kalman([100]*50)))
        self.assertEqual(kalman([]), [])

    def test_filter_causal(self):
        a = [100, 101, 99, 105]
        self.assertEqual(kalman(a), kalman(a+[500])[:len(a)])
        with self.assertRaises(ValueError): kalman([100, 0])

    def test_features(self):
        self.assertIsNone(sample_features([100]*19))
        f = sample_features([100]*20)
        self.assertEqual(f['volatility'], 0)
        self.assertAlmostEqual(f['filter_gap'], 0)

    def test_restart_and_sticky_halt(self):
        d = PersistentDesk('demo', self.path)
        now = time.time()-1
        d.ingest(BASE, now)
        self.assertTrue(d.command('start'))
        for i in range(1, 30):
            d.ingest({s:v*(1+i*.002) for s,v in BASE.items()}, now+i*.01)
        self.assertTrue(d.positions)
        d.command('halt')
        reopened = PersistentDesk('demo', self.path)
        self.assertEqual(reopened.positions, d.positions)
        self.assertEqual(reopened.equity(), d.equity())
        self.assertTrue(reopened.halted)
        self.assertFalse(reopened.enabled)
        self.assertFalse(reopened.command('start'))
        self.assertEqual(len(list(reopened.store.ticks())), 30)

    def test_feed_separation(self):
        Store(self.path, 'demo')
        with self.assertRaises(ValueError): Store(self.path, 'public')

    def test_storage_failure(self):
        d = PersistentDesk('demo', self.path)
        d.ingest(BASE)
        with patch.object(d.store, 'save', side_effect=sqlite3.OperationalError):
            self.assertFalse(d.command('start'))
        self.assertTrue(d.halted)
        self.assertFalse(d.enabled)
        self.assertFalse(d.command('start'))

    def test_monotonic(self):
        d = PersistentDesk('demo', self.path)
        d.ingest(BASE, 100)
        with self.assertRaises(ValueError): d.ingest(BASE, 100)
        self.assertEqual(len(list(d.store.ticks())), 1)

    def test_replay_repeatability(self):
        d = PersistentDesk('demo', self.path)
        for i in range(50):
            d.ingest({s:v*(1+i*.002) for s,v in BASE.items()}, 100+i)
        a, b = replay(d.store), replay(d.store)
        self.assertEqual(a, b)
        self.assertEqual(a['samples'], 50)
        self.assertGreater(len(a['recent_closed_trades']), 0)
        self.assertTrue(math.isfinite(a['net_pnl']))

    def test_empty_replay(self):
        r = replay(Store(self.path,'demo'))
        self.assertEqual(r['samples'], 0)
        self.assertEqual(r['net_pnl'], 0)


if __name__ == '__main__': unittest.main()
