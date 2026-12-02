import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from binance_history import collect,save
from binance_structure import Candle

STEP=900000
def feed(url):
    q=parse_qs(urlsplit(url).query)
    s=int(q["startTime"][0]);n=int(q["limit"][0])
    return [[s+i*STEP,"10","11","9","10","1",s+(i+1)*STEP-1] for i in range(n)]
class HistoryTests(unittest.TestCase):
    def test_pages_and_manifest(self):
        rows=collect("ETHUSDT","15m",0,1001*STEP,fetch=feed,pause=lambda _:None,now=1001*STEP)
        self.assertEqual(len(rows),1001)
        self.assertEqual(rows[-1].t,1000*STEP)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sample.csv"
            m=save(p,rows,"ETHUSDT","15m")
            self.assertEqual(len(m["sha256"]),64)
            self.assertEqual(m["rows"],1001)
            with self.assertRaises(FileExistsError):save(p,rows,"ETHUSDT","15m")
    def test_gap_and_future(self):
        def broken(url):
            rows=feed(url);rows[1][0]+=STEP;return rows
        with self.assertRaises(ValueError):collect("ETHUSDT","15m",0,60*STEP,fetch=broken,now=60*STEP)
        with self.assertRaises(ValueError):collect("ETHUSDT","15m",0,60*STEP,fetch=feed,now=59*STEP)
    def test_replay_archive_integrity(self):
        import json
        from binance_replay import load_verified
        rows=[Candle(i*STEP,10,11,9,10,1) for i in range(100)]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sample.csv"
            m=save(p,rows,"ETHUSDT","15m")
            self.assertEqual(load_verified(p,"15m"),(rows,m))
            with self.assertRaises(ValueError):load_verified(p,"1h")
            mp=p.with_suffix(".csv.json")
            mp.write_text(json.dumps(dict(m,rows=99)),encoding="utf-8")
            with self.assertRaises(ValueError):load_verified(p,"15m")
            mp.write_text(json.dumps(m),encoding="utf-8")
            with p.open("a",encoding="utf-8") as f:f.write("\\n")
            with self.assertRaises(ValueError):load_verified(p,"15m")

if __name__=="__main__":unittest.main()
