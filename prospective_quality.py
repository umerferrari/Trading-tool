"""Prospective ledger coverage diagnostics. No execution or model promotion. MIT."""
import math

def quality(rows,step,as_of):
    """Rows: (closed,target,generated,realized), strictly ordered by closed.
    Count only matured prediction opportunities; first recorded close starts
    the observation window. A skipped interval is not retroactively a prediction.
    """
    if type(step) is not int or step<=0 or type(as_of) is not int or as_of<0:
        raise ValueError('Invalid diagnostic clock')
    previous=None
    first=None
    matured=resolved=expired=current=0
    lags=[]
    for closed,target,generated,realized in rows:
        if any(type(v) is not int for v in (closed,target,generated)) or closed<=0 or closed%step or target!=closed+step or not closed<=generated<target or generated>as_of or (previous is not None and closed<=previous):
            raise ValueError('Invalid prospective timestamps')
        if realized is not None and (target>as_of or not math.isfinite(realized) or realized<=-1):
            raise ValueError('Invalid realized outcome')
        if first is None:first=closed
        previous=closed
        lags.append(generated-closed)
        if target<=as_of:
            matured+=1
            if realized is None:expired+=1
            else:resolved+=1
        else:current+=1
    expected=max(0,(as_of-first)//step) if first is not None else 0
    missing=expected-matured
    if missing<0:raise ValueError('Invalid coverage counts')
    sorted_lags=sorted(lags)
    p95=sorted_lags[math.ceil(.95*len(sorted_lags))-1] if sorted_lags else None
    return {'as_of_ms':as_of,'first_closed_ms':first,'expected_matured':expected,
            'matured_recorded':matured,'resolved':resolved,'expired_unresolved':expired,
            'current_pending':current,'missing_prediction_windows':missing,
            'resolved_coverage':resolved/expected if expected else None,
            'generation_lag_p95_ms':p95,'automatic_promotion':False,
            'limitations':'Coverage from first recorded prediction, not host uptime. Generation lag is candle-close to recorded prediction, not execution latency.'}
