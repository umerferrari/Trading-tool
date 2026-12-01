import json
import unittest
from live_release import read_release
SHA='a'*40
class Response:
    def __init__(self,data,ok=True):self.data=data;self.ok=ok;self.disposed=False
    def body(self):return self.data
    def dispose(self):self.disposed=True
class Page:
    def __init__(self,response):self.response=response;self.request=self
    def get(self,url,**kwargs):self.url=url;self.kwargs=kwargs;return self.response
class ReleaseBindingTests(unittest.TestCase):
    def test_exact_stamp_and_no_cache(self):
        r=Response(json.dumps({'commit':SHA}).encode());p=Page(r)
        self.assertEqual(read_release(p,'https://example.org/desk/',SHA),SHA)
        self.assertEqual(p.url,'https://example.org/desk/release.json?commit='+SHA)
        self.assertEqual(p.kwargs['headers']['Cache-Control'],'no-cache');self.assertTrue(r.disposed)
    def test_missing_changed_invalid_and_large_stamps_fail_closed(self):
        for raw,ok in [(b'{}',True),(json.dumps({'commit':'b'*40}).encode(),True),(b'x'*4097,True),(b'{}',False)]:
            r=Response(raw,ok)
            with self.assertRaises(ValueError):read_release(Page(r),'https://example.org/',SHA)
            self.assertTrue(r.disposed)
        with self.assertRaises(ValueError):read_release(Page(Response(b'{}')),'https://example.org/','bad')
