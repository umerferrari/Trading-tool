"""Read-only existing-host preflight for Ferrari Quant. Never install or start services. MIT."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time
from host_monitor import observe

UNITS=('quant-continuous.service','quant-background-paper.service','quant-research-dashboard.service','quant-health-monitor.timer')
MIN_FREE=1024**3

def command(args,cwd):
    try:
        proc=subprocess.run(args,cwd=cwd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=8,check=False)
        return proc.returncode,proc.stdout.strip()[:4096]
    except (OSError,subprocess.TimeoutExpired):
        return -1,''

def collect(root,run=command,monitor=observe,clock=lambda:int(time.time()*1000)):
    root=Path(root).resolve()
    code,revision=run(['git','rev-parse','HEAD'],root)
    rc,status=run(['git','status','--porcelain','--untracked-files=no'],root)
    clean=rc==0 and not status
    exact=code==0 and bool(re.fullmatch('[a-f0-9]{40}',revision))
    data=root/'data'
    private=data.is_dir() and not data.is_symlink() and data.stat().st_uid==os.getuid() and data.stat().st_mode&0o077==0
    expected=(Path.home()/'Trading-tool').resolve()==root
    python=root/'.venv/bin/python'
    units={}
    for unit in UNITS:
        _,output=run(['systemctl','--user','show',unit,'--property=LoadState,ActiveState,UnitFileState,FragmentPath'],root)
        props=dict(line.split('=',1) for line in output.splitlines() if '=' in line)
        # Compare actual unit file bytes, not just similarly named services.
        path=Path(props.get('FragmentPath',''))
        source=root/'deploy'/unit
        try:same=path.is_file() and source.is_file() and path.read_bytes()==source.read_bytes()
        except OSError:same=False
        units[unit]={'loaded':props.get('LoadState')=='loaded','active':props.get('ActiveState')=='active',
                     'enabled':props.get('UnitFileState') in ('enabled','enabled-runtime'),'matches_repository':same}
    free=shutil.disk_usage(root).free
    local=monitor()
    checks={'linux':platform.system()=='Linux','source_revision':exact,'clean_tracked_checkout':clean,'expected_service_path':expected,
            'private_data_dir':private,'venv_present':python.is_file() and os.access(python,os.X_OK),'minimum_free_bytes':free>=MIN_FREE,
            'services_active_enabled_matching':all(all(v.values()) for v in units.values()),
            'local_endpoint_reachable':local.get('endpoint_reachable') is True,'research_heartbeat':local.get('research_state')=='healthy heartbeat',
            'paper_paused':local.get('paper_state')=='paused paper'}
    return {'schema':1,'observed_ms':clock(),'source_sha':revision if exact else None,'checks':checks,'units':units,'free_bytes':free,
            'preflight_pass':all(checks.values()),'persistent_host_acceptance':False,'independent_security_acceptance':False,
            'limitations':'Read-only point-in-time preflight. No installation, credentials, external reachability or guaranteed uptime.'}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path.cwd());p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();os.umask(0o077);result=collect(a.root)
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps(result,allow_nan=False));return 0 if result['preflight_pass'] else 1
if __name__=='__main__':raise SystemExit(main())
