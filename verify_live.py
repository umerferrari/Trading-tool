"""Opt-in read-only external smoke check. No wallets, orders or secrets. MIT."""
import argparse
import json
import sys
from urllib.request import urlopen
from app import public_mids
from market_history import download

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--website',action='store_true',help='Also verify expected GitHub Pages HTML')
    p.add_argument('--expected-commit',help='Assert deployed revision from release.json'); a=p.parse_args()
    def website():
        with urlopen('https://umerferrari.github.io/Trading-tool/',timeout=15) as response:
            data=response.read(250001)
            if response.status!=200 or b'FERRARI QUANT' not in data or b'ui.mjs' not in data:
                raise ValueError('Expected dashboard HTML not found')
        if a.expected_commit:
            with urlopen('https://umerferrari.github.io/Trading-tool/release.json?commit='+a.expected_commit,timeout=15) as response:
                stamp=json.load(response)
            if stamp.get('commit')!=a.expected_commit: raise ValueError('Deployed release does not match expected commit')
        return 'dashboard HTML found; browser WebSocket still needs verification'
    checks={'public_mids':lambda:sorted(public_mids()),'closed_candles':lambda:len(download('BTC','1m',10))}
    if a.website: checks['website']=website
    results={}
    for name,fn in checks.items():
        try: results[name]={'ok':True,'result':fn()}
        except Exception as e: results[name]={'ok':False,'error':str(e)}
    print(json.dumps(results,indent=2))
    return 0 if all(x['ok'] for x in results.values()) else 1

if __name__=='__main__': sys.exit(main())
