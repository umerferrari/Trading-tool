"""Native tree contribution diagnostics for a frozen prediction. No order path. MIT."""
import math

FEATURE_NAMES=('log_return_5','log_return_20','volatility_20','log_return_1')
METHOD='native_tree_raw_margin'

def number(x):
    return type(x) in (int,float) and math.isfinite(x)

def validate_explanation(x):
    """Allowlist only fixed-size numerical diagnostics; reject inconsistent sums."""
    if not isinstance(x,dict) or x.get('method')!=METHOD:return None
    v=x.get('values')
    if not isinstance(v,list) or len(v)!=4 or not all(number(a) for a in v):return None
    clean={'method':METHOD,'values':v[:]}
    for key in ('xgboost','lightgbm'):
        row=x.get(key)
        if not isinstance(row,dict):return None
        margin,bias,contrib=row.get('margin'),row.get('bias'),row.get('contributions')
        if not number(margin) or not number(bias) or not isinstance(contrib,list) or len(contrib)!=4 or not all(number(a) for a in contrib):return None
        try:total=math.fsum([bias,*contrib])
        except (ValueError,OverflowError):return None
        if not math.isclose(total,margin,rel_tol=1e-5,abs_tol=1e-4):return None
        clean[key]={'margin':margin,'bias':bias,'contributions':contrib[:]}
    return clean

def explain(a,b,z):
    """Per-model raw margins, not a decomposition of the calibrated ensemble."""
    import numpy as np
    import xgboost as xgb
    z=np.asarray(z,dtype=float)
    if z.shape!=(1,4) or not np.isfinite(z).all():return None
    da=xgb.DMatrix(z)
    xa=np.asarray(a.get_booster().predict(da,pred_contribs=True),float).reshape(-1)
    lb=np.asarray(b.predict(z,pred_contrib=True,num_threads=1),float).reshape(-1)
    if xa.shape!=(5,) or lb.shape!=(5,):return None
    xmargin=float(a.get_booster().predict(da,output_margin=True)[0])
    lmargin=float(b.predict(z,raw_score=True,num_threads=1)[0])
    return validate_explanation({'method':METHOD,'values':z[0].tolist(),'xgboost':{'margin':xmargin,'bias':float(xa[-1]),'contributions':xa[:-1].tolist()},'lightgbm':{'margin':lmargin,'bias':float(lb[-1]),'contributions':lb[:-1].tolist()}})
