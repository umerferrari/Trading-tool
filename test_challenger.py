import unittest
import numpy as np
from challenger import compare_probabilities

class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.y=np.tile([0,1],60);self.moves=np.where(self.y,.02,-.02);self.a=np.full(120,.5);self.b=np.where(self.y,.8,.2)
    def test_improved_fixture(self):
        r=compare_probabilities(self.a,self.b,self.y,self.moves,None,.6,12)
        self.assertLess(r['illustrative_block_bootstrap_95pct'][1],0);self.assertTrue(r['candidate_for_review']);self.assertIn('never promotes',r['status'])
    def test_identical(self):
        r=compare_probabilities(self.a,self.a,self.y,self.moves,None,None,12)
        self.assertFalse(r['candidate_for_review']);self.assertEqual(r['brier_delta'],0)
    def test_costs_and_gate(self):
        r=compare_probabilities(self.a,self.b,self.y,self.moves,None,.6,500)
        self.assertFalse(r['candidate_for_review'])
    def test_invalid_shapes_and_values(self):
        for b in (self.b[:4],np.full(120,float('nan')),np.full(120,2.)):
            with self.assertRaises(ValueError):compare_probabilities(self.a,b,self.y,self.moves,None,.6,12)
    def test_deterministic(self):
        args=(self.a,self.b,self.y,self.moves,None,.6,12)
        self.assertEqual(compare_probabilities(*args),compare_probabilities(*args))
