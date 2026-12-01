"""Bind actual browser acceptance to the deployed immutable release stamp. MIT."""
import os
import re
from urllib.parse import urljoin
def read_release(page,base,expected=None):
    expected=expected or os.environ.get('EXPECTED_COMMIT')
    if expected is not None and not re.fullmatch(r'[0-9a-f]{40}',expected):raise ValueError('Invalid expected release SHA')
    url=urljoin(base,'release.json')
    if expected:url+='?commit='+expected
    response=page.request.get(url,headers={'Cache-Control':'no-cache'},timeout=15000)
    try:
        if not response.ok:raise ValueError('Release stamp unavailable')
        raw=response.body()
        if len(raw)>4096:raise ValueError('Oversized release stamp')
        import json
        data=json.loads(raw)
        actual=data.get('commit') if isinstance(data,dict) else None
        if not isinstance(actual,str) or not re.fullmatch(r'[0-9a-f]{40}',actual):raise ValueError('Invalid deployed release SHA')
        if expected and actual!=expected:raise ValueError('Deployed release changed during browser acceptance')
        return actual
    finally:response.dispose()
