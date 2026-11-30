import unittest
from book_replay import Book
from execution_lab import Trade, passive_replay, funding_cashflow

class ExecutionLabTests(unittest.TestCase):
    def setUp(self): self.book=Book(100,((99,3),),((101,4),))
    def test_queue_and_partial(self):
        a=passive_replay(self.book,[Trade(101,'sell',99,2,'a'),Trade(102,'sell',99,2,'b')],'buy',3,200)
        self.assertEqual(a['filled'],1);self.assertEqual(a['remaining'],2);self.assertEqual(a['status'],'partial')
    def test_no_future_or_wrong_side(self):
        a=passive_replay(self.book,[Trade(100,'sell',99,100,'a'),Trade(101,'buy',99,100,'b'),Trade(102,'sell',98,100,'c'),Trade(201,'sell',99,100,'d')],'buy',3,200)
        self.assertEqual(a['filled'],0)
    def test_sell_and_fee(self):
        a=passive_replay(self.book,[Trade(101,'buy',101,6,'a')],'sell',2,200,2)
        self.assertEqual(a['filled'],2);self.assertAlmostEqual(a['fee'],.0404)
    def test_duplicates_rejected(self):
        t=Trade(101,'sell',99,5,'a')
        with self.assertRaises(ValueError): passive_replay(self.book,[t,t],'buy',1,200)
    def test_funding_sign(self):
        e=[(100,100,.01),(200,110,.02)]
        self.assertAlmostEqual(funding_cashflow(2,e)['cashflow'],-6.4)
        self.assertAlmostEqual(funding_cashflow(-2,e)['cashflow'],6.4)
    def test_invalid_funding(self):
        with self.assertRaises(ValueError): funding_cashflow(1,[(100,100,.01),(100,101,.01)])
        with self.assertRaises(ValueError): funding_cashflow(1,[(100,100,float('nan'))])

if __name__=='__main__': unittest.main()
