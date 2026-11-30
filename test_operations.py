import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from contextlib import closing
from operations import backup, health

class OpsTests(unittest.TestCase):
    def test_health_missing_stale_future_and_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'status.json';self.assertFalse(health(p,200000)['ok'])
            for stamp,status,ok in [(199000,'shadow research only',True),(1,'shadow research only',False),(200001,'shadow research only',False),(199000,'unavailable',False)]:
                p.write_text(json.dumps({'checked_at_ms':stamp,'status':status}));self.assertEqual(health(p,200000)['ok'],ok)
    def test_online_backup_and_verified_restore(self):
        with tempfile.TemporaryDirectory() as t:
            s,b,r=[Path(t)/x for x in ('source.db','backup.db','restore.db')]
            with closing(sqlite3.connect(s)) as db:
                db.execute('PRAGMA journal_mode=WAL');db.execute('CREATE TABLE t(v INTEGER)');db.execute('INSERT INTO t VALUES(42)');db.commit()
                info=backup(s,b);db.execute('INSERT INTO t VALUES(99)');db.commit()
            backup(b,r,info['sha256'])
            with closing(sqlite3.connect(r)) as db:self.assertEqual(db.execute('SELECT v FROM t').fetchall(),[(42,)])
            with self.assertRaises(FileExistsError):backup(s,r)
            with self.assertRaises(ValueError):backup(b,Path(t)/'bad.db','0'*64)
    def test_invalid_source_cleanup(self):
        with tempfile.TemporaryDirectory() as t:
            s,r=Path(t)/'invalid.db',Path(t)/'out.db';s.write_text('not a database')
            with self.assertRaises(sqlite3.DatabaseError):backup(s,r)
            self.assertFalse(r.exists())
