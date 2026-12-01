"""Linux process-tree metrics for the dedicated Playwright Chromium session.
No command lines, user names or unrelated process details are exported. MIT.
"""
import os
import platform
from pathlib import Path
import time

CHROME_NAMES={'chrome','chromium','chromium-browser','chrome-headless-shell','headless_shell','chrome_crashpad_handler','chrome_crashpad'}
RSS_BUDGET=1536*1024*1024
CORE_BUDGET=2.0

def parse_stat(raw):
    # comm is parenthesized and may contain spaces or closing parentheses.
    end=raw.rfind(')');start=raw.find('(')
    if start<1 or end<start:raise ValueError('Malformed process stat')
    pid=int(raw[:start].strip());name=raw[start+1:end];fields=raw[end+1:].split()
    if len(fields)<22:raise ValueError('Incomplete process stat')
    return {'pid':pid,'name':name,'ppid':int(fields[1]),'cpu_ticks':int(fields[11])+int(fields[12]),'start_ticks':int(fields[19]),'rss_pages':int(fields[21])}

def descendants(rows,root):
    children={}
    for r in rows:children.setdefault(r['ppid'],[]).append(r)
    seen={root};todo=[root];out=[]
    while todo:
        for r in children.get(todo.pop(),()):
            if r['pid'] not in seen:
                seen.add(r['pid']);todo.append(r['pid']);out.append(r)
    return out

def pss_bytes(folder):
    try:
        for line in (folder/'smaps_rollup').read_text().splitlines():
            if line.startswith('Pss:'):
                fields=line.split()
                if len(fields)==3 and fields[2]=='kB':return int(fields[1])*1024
    except (OSError,ValueError):pass
    return None

def sample(root=None,proc=Path('/proc'),clock=time.monotonic):
    root=os.getpid() if root is None else root
    if platform.system()!='Linux' or not proc.is_dir():return {'available':False,'reason':'Linux procfs unavailable'}
    rows=[]
    for folder in proc.iterdir():
        if not folder.name.isdigit():continue
        try:rows.append(parse_stat((folder/'stat').read_text()))
        except (OSError,ValueError,IndexError):continue
    page_size=os.sysconf('SC_PAGE_SIZE');ticks=os.sysconf('SC_CLK_TCK')
    processes={}
    for r in descendants(rows,root):
        folder=proc/str(r['pid'])
        try:exe=Path(os.readlink(folder/'exe')).name
        except OSError:continue
        if exe not in CHROME_NAMES:continue
        try:
            # Recheck identity after optional PSS read to avoid mixing recycled PIDs.
            pss=pss_bytes(folder);after=parse_stat((folder/'stat').read_text())
            if after['start_ticks']!=r['start_ticks'] or after['pid']!=r['pid']:continue
        except (OSError,ValueError,IndexError):continue
        key=f"{r['pid']}:{r['start_ticks']}"
        processes[key]={'cpu_seconds':after['cpu_ticks']/ticks,'rss_bytes':max(0,after['rss_pages'])*page_size,'pss_bytes':pss}
    if not processes:return {'available':False,'reason':'No readable Chromium descendants of this test process'}
    return {'available':True,'monotonic_s':clock(),'processes':processes}

def summarize(samples):
    if len(samples)<2 or not all(s.get('available') for s in samples):
        return {'available':False,'reason':'Missing process-tree samples','samples_available':sum(bool(s.get('available')) for s in samples),'sample_count':len(samples)}
    elapsed=samples[-1]['monotonic_s']-samples[0]['monotonic_s']
    if elapsed<=0 or any(b['monotonic_s']<=a['monotonic_s'] for a,b in zip(samples,samples[1:])):raise ValueError('Invalid sampling clock')
    rss=[];pss=[];cpu=0.;created=0;exited=0;series=[]
    for s in samples:
        values=s['processes'].values()
        rss.append(sum(v['rss_bytes'] for v in values))
        pss.append(sum(v['pss_bytes'] for v in values) if all(v['pss_bytes'] is not None for v in values) else None)
        series.append({'elapsed_s':round(s['monotonic_s']-samples[0]['monotonic_s'],3),'process_count':len(s['processes']),'aggregate_rss_bytes':rss[-1],'aggregate_pss_bytes':pss[-1]})
    for a,b in zip(samples,samples[1:]):
        x,y=a['processes'],b['processes'];created+=len(y.keys()-x.keys());exited+=len(x.keys()-y.keys())
        for k in x.keys()&y.keys():
            delta=y[k]['cpu_seconds']-x[k]['cpu_seconds']
            if delta<0:raise ValueError('Process CPU clock regressed')
            cpu+=delta
    return {'available':True,'sample_count':len(samples),'elapsed_s':elapsed,'peak_aggregate_rss_bytes':max(rss),
        'peak_aggregate_pss_bytes':max(pss) if all(x is not None for x in pss) else None,
        'observed_cpu_seconds_lower_bound':cpu,'mean_cpu_cores_lower_bound':cpu/elapsed,
        'processes_added_between_samples':created,'processes_removed_between_samples':exited,
        'machine':platform.machine(),'os':platform.system(),'logical_cpu_count':os.cpu_count(),
        'budgets':{'peak_aggregate_rss_bytes':RSS_BUDGET,'mean_cpu_cores_lower_bound':CORE_BUDGET},
        'samples':series,'limitations':'Sampled Linux Chromium descendant process tree; aggregate RSS double counts shared pages, PSS only if all processes readable. CPU lower bound counts surviving process identities between samples; short-lived or reparented processes may be missed. Not total machine CPU, physical mobile measurements, or uptime.'}

def assert_budget(report):
    assert report['available'],report
    assert report['peak_aggregate_rss_bytes']<=RSS_BUDGET,report
    assert 0<=report['mean_cpu_cores_lower_bound']<=CORE_BUDGET,report
