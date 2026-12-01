import unittest
from process_profile import parse_stat,descendants,summarize,assert_budget,RSS_BUDGET
class ProfileTests(unittest.TestCase):
    def test_stat_comm_and_identity(self):
        fields=['S']+['0']*21
        fields[1]='42';fields[11]='12';fields[12]='5';fields[19]='999';fields[21]='123'
        r=parse_stat('123 (chrome ) worker) '+' '.join(fields))
        self.assertEqual(r,{'pid':123,'name':'chrome ) worker','ppid':42,'cpu_ticks':17,'start_ticks':999,'rss_pages':123})
    def test_descendant_scope(self):
        rows=[{'pid':2,'ppid':1},{'pid':3,'ppid':2},{'pid':4,'ppid':99}]
        self.assertEqual([x['pid'] for x in descendants(rows,1)],[2,3])
    def test_churn_and_shared_rss_disclosed(self):
        def s(t,p):return {'available':True,'monotonic_s':t,'processes':p}
        def p(cpu,rss,pss):return {'cpu_seconds':cpu,'rss_bytes':rss,'pss_bytes':pss}
        r=summarize([s(1,{'a':p(2,100,50),'b':p(4,100,None)}),s(3,{'a':p(3,150,80),'c':p(1,200,100)})])
        self.assertEqual(r['observed_cpu_seconds_lower_bound'],1)
        self.assertEqual(r['mean_cpu_cores_lower_bound'],.5)
        self.assertEqual(r['peak_aggregate_rss_bytes'],350)
        self.assertIsNone(r['peak_aggregate_pss_bytes'])
        self.assertEqual(r['processes_added_between_samples'],1)
        self.assertEqual(r['processes_removed_between_samples'],1)
        assert_budget(r)
        with self.assertRaises(AssertionError):assert_budget({**r,'peak_aggregate_rss_bytes':RSS_BUDGET+1})
    def test_missing_or_clock_failure_not_success(self):
        self.assertFalse(summarize([{'available':False}])['available'])
        with self.assertRaises(ValueError):summarize([{'available':True,'monotonic_s':1,'processes':{}},{'available':True,'monotonic_s':1,'processes':{}}])
if __name__=='__main__':unittest.main()
