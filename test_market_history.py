import unittest
from market_history import validate, download


def candle(t):
    return {'s':'BTC','i':'1m','t':t,'T':t+59999,'o':'100','h':'102','l':'99','c':'101','v':'1'}


class HistoryTests(unittest.TestCase):
    def test_closed_sorted_unique(self):
        self.assertEqual(validate([candle(60000),candle(0),candle(0),candle(120000)],'BTC','1m',0,120000),[(60000,101.),(120000,101.)])

    def test_gap(self):
        with self.assertRaises(ValueError): validate([candle(0),candle(120000)],'BTC','1m',0,180000)

    def test_missing_edges(self):
        with self.assertRaises(ValueError): validate([candle(60000)],'BTC','1m',0,120000)

    def test_bad_values(self):
        for changes in [{'c':'nan'},{'h':'98'},{'s':'ETH'},{'T':5}]:
            with self.assertRaises(ValueError): validate([{**candle(0),**changes}],'BTC','1m',0,60000)

    def test_conflicting_duplicate(self):
        with self.assertRaises(ValueError): validate([candle(0),{**candle(0),'c':'100'}],'BTC','1m',0,60000)

    def test_request_bounds(self):
        with self.assertRaises(ValueError): download('BTC','1m',501)


    def test_decimal_preservation_and_conflicting_nearby_close(self):
        from decimal import Decimal
        a={**candle(0),'c':'100.000000000000000001'}
        b={**a,'c':'100.000000000000000002'}
        self.assertEqual(validate([a],'BTC','1m',0,60000,exact=True),[(60000,Decimal(a['c']))])
        with self.assertRaises(ValueError):validate([a,b],'BTC','1m',0,60000)
        with self.assertRaises(ValueError):validate([{**a,'t':0.1}],'BTC','1m',0,60000)
if __name__=='__main__': unittest.main()
