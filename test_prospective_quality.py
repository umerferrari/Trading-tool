import unittest
from prospective_quality import quality

class QualityTests(unittest.TestCase):
    def test_current_pending_is_not_expired(self):
        q=quality([(60,120,61,.01),(120,180,121,None)],60,125)
        self.assertEqual(q['current_pending'],1)
        self.assertEqual(q['expired_unresolved'],0)
        self.assertEqual(q['resolved_coverage'],1)
    def test_gap_and_expired_target_are_separate(self):
        q=quality([(60,120,61,.01),(180,240,185,None),(240,300,242,None)],60,245)
        self.assertEqual(q['expected_matured'],3)
        self.assertEqual(q['missing_prediction_windows'],1)
        self.assertEqual(q['expired_unresolved'],1)
        self.assertEqual(q['current_pending'],1)
        self.assertAlmostEqual(q['resolved_coverage'],1/3)
        self.assertEqual(q['generation_lag_p95_ms'],5)
    def test_no_data_or_first_current_has_no_coverage(self):
        self.assertIsNone(quality([],60,120)['resolved_coverage'])
        self.assertIsNone(quality([(60,120,61,None)],60,62)['resolved_coverage'])
    def test_invalid_future_realized_or_duplicate_rejected(self):
        for rows in [[(60,120,61,.1)],[(60,120,65,None),(60,120,65,None)],[(60,120,90,None)]]:
            with self.assertRaises(ValueError):quality(rows,60,70)
