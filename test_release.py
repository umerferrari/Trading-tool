"""Regression tests for release hardening. SPDX-License-Identifier: MIT."""
import time
import unittest
from app import BASE, Desk

class ReleaseTests(unittest.TestCase):
    def test_feed_gap_requires_manual_resume(self):
        d=Desk(); now=time.time()-20; d.ingest(BASE,now)
        d.enabled=True
        d.ingest(BASE,now+20)
        self.assertFalse(d.enabled)
        self.assertTrue(d.command('start'))

    def test_future_tick_cannot_enable_entries(self):
        d=Desk(); d.ingest(BASE,time.time()+60)
        self.assertFalse(d.command('start'))
        self.assertFalse(d.snapshot()['fresh'])

    def test_invalid_timestamp_pauses(self):
        d=Desk(); d.ingest(BASE); d.enabled=True
        with self.assertRaises(ValueError): d.ingest(BASE,float('nan'))
        self.assertFalse(d.enabled)

    def test_gap_keeps_exit_management(self):
        d=Desk(); now=time.time()-20; d.ingest(BASE,now)
        d.positions['BTC']={'qty':.005,'side':1,'entry':BASE['BTC'],'fee':0}
        d.enabled=True
        d.ingest({**BASE,'BTC':BASE['BTC']*.9},now+20)
        self.assertFalse(d.enabled); self.assertNotIn('BTC',d.positions)

if __name__=='__main__': unittest.main()
