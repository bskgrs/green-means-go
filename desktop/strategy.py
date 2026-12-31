"""Conditional one-stop driver-time comparisons. Shared Monte Carlo worlds."""
import math
import numpy as np

DEFAULT=dict(loss=23.,slope=0.,advantage=1.5,traffic=0.,rho=.6,tolerance=1.,maxage=58,
             inventory=True,finish=False,pitmode="auto",newcompound="AUTO")
DRAWS=1024
SEED=71219
DRY={"SOFT","MEDIUM","HARD"}
def options(overrides):
    p={**DEFAULT,**overrides}
    if set(p)!=set(DEFAULT):raise ValueError("Unknown scenario parameter")
    for k,lo,hi in [("loss",4,80),("slope",-2,2),("advantage",-8,10),("traffic",0,25),("rho",0,.95),("tolerance",0,20),("maxage",2,90)]:
        if type(p[k]) not in (float,int) or not math.isfinite(p[k]) or not lo<=p[k]<=hi:raise ValueError("Invalid "+k)
    if p["pitmode"] not in ("auto","scenario","observed") or p["newcompound"] not in DRY|{"AUTO","INTERMEDIATE","WET"}:raise ValueError("Invalid scenario")
    if type(p["finish"])!=bool or type(p["inventory"])!=bool or p["maxage"]!=int(p["maxage"]):raise ValueError("Invalid feasibility controls")
    return p

def legal(compounds):
    used=set(compounds)
    return bool(used & {"INTERMEDIATE","WET"} or len(used & DRY)>=2 and used & {"MEDIUM","HARD"})

def alternatives(s,p,new):
    # k is the number of remaining laps on the old set, INCLUDING the inlap.
    R=s["remaining"]; age=s["age"]
    alts=[k for k in range(1,R) if p["inventory"] and age+k<=p["maxage"]
          and R-k<=p["maxage"] and legal(s["compounds"]+[new])]
    if p["finish"] and age+R<=p["maxage"] and legal(s["compounds"]):alts.append(R)
    return alts

def quant(x):
    return [float(v) for v in np.quantile(x,[.1,.5,.9])]

def estimate(history):
    a=np.array(history,float)
    x=a[:,1]-a[-1,1]; y=a[:,2]
    X=np.column_stack([np.ones(len(x)),x])
    inv=np.linalg.pinv(X)
    beta=inv@y
    res=y-X@beta
    # Circular pairs resample adjacent residuals for conditional fit uncertainty.
    rng=np.random.default_rng(SEED)
    starts=rng.integers(0,len(x),(DRAWS,(len(x)+1)//2))
    idx=np.stack([starts,(starts+1)%len(x)],axis=2).reshape(DRAWS,-1)[:,:len(x)]
    bs=np.column_stack([np.ones(len(x)),x])@beta+(res-res.mean())[idx]
    params=bs@inv.T
    return dict(level=float(beta[0]),trend=float(beta[1]),sd=float(np.sqrt(sum(res**2)/(len(x)-2))),
                span=float(x.max()-x.min()),n=len(x),params=params)

def segments(laps):
    runs=[]
    for lap in sorted(laps):
        if runs and lap==runs[-1][-1]+1:runs[-1].append(lap)
        else:runs.append([lap])
    return [[r[0],r[-1]] for r in runs]

def simulate(s,p,fit,ks,empirical,pace_bands=False,path_k=None):
    rng=np.random.default_rng(SEED+1); R=s["remaining"]; t=np.arange(1,R+1)
    level,beta=fit["params"].T
    trend=beta+p["slope"]
    # Linear extrapolation over one observed age span, flat beyond. Scenario only.
    old=level[:,None]+trend[:,None]*np.minimum(t,fit["span"])
    # New set starts relative to the current estimated pace; compound effect is assumed.
    fresh_gain=p["advantage"]+rng.triangular(-1,0,1,DRAWS)
    new_slope=rng.triangular(-.10,.10,.30,DRAWS)
    # Common calendar-lap conditions AND set-specific variation. AR innovations
    # are paired across alternatives, including fresh-set age since the stop.
    def ar():
        z=rng.normal(size=(DRAWS,R))
        for j in range(1,R):z[:,j]=p["rho"]*z[:,j-1]+math.sqrt(1-p["rho"]**2)*z[:,j]
        return z*fit["sd"]/math.sqrt(2)
    common=ar(); old=old+ar()
    fresh=level[:,None]-fresh_gain[:,None]+new_slope[:,None]*(t-1)+ar()
    if min(old.min()+common.min(),fresh.min()+common.min())<=0:raise ValueError("Scenario produces nonpositive lap time")
    totals=np.zeros((DRAWS,len(ks)))
    if empirical:
        pit=rng.choice([x["total"] for x in s["pit_samples"]],DRAWS)
    else:
        pit=p["loss"]*rng.triangular(.75,1,1.25,DRAWS)
    # Traffic is additional multi-lap delay beyond the paired-stop excess window.
    traffic=rng.triangular(0,1,2,DRAWS)*p["traffic"]
    cumulative=lambda a:np.column_stack([np.zeros(DRAWS),a.cumsum(axis=1)])
    pre,post=cumulative(old),cumulative(fresh)
    for j,k in enumerate(ks):
        totals[:,j]=common.sum(axis=1)+pre[:,k]+post[:,R-k]
        if k<R: totals[:,j]+=pit+traffic*min(1,max(0,R-k-1)/3)
    if path_k is not None:
        k=path_k
        times=np.column_stack((old[:,:k],fresh[:,:R-k]))+common
        if k<R:
            times[:,k]+=pit
            for age in range(1,min(4,R-k)):
                times[:,k+age]+=traffic/3
        return times.cumsum(axis=1)
    curve=np.quantile(old+common,[.1,.5,.9],axis=0).T.tolist() if pace_bands else []
    fresh_curves={}
    if pace_bands:
        for k in ks:
            if k<R:
                fresh_curves[k]=np.quantile(fresh[:,:R-k]+common[:,k:],[.1,.5,.9],axis=0).T.tolist()
    return totals,quant(pit),curve,fresh_curves

def summarize(totals,ks,R,n,tol):
    means=totals.mean(axis=0)
    ref=ks.index(1) if 1 in ks else 0
    delta=totals-totals[:,[ref]]
    path_min=totals.min(axis=1)
    out=[]
    for j,k in enumerate(ks):
        d=delta[:,j]
        out.append(dict(k=k,lap=(n+k if k<R else None),mean=float(means[j]),quantiles=quant(totals[:,j]),
                        delta=float(d.mean()),prob=float((d<0).mean()),tie=float((d==0).mean()),
                        mcse=float(d.std(ddof=1)/math.sqrt(len(d))),regret=float(means[j]-means.min()),
                        hindsight=float((totals[:,j]-path_min).mean()),downside=float(np.quantile(d,.9))))
    best_index=int(np.argmin(means))
    near=[a for a in out if a["regret"]<=tol+1e-9]
    # With paired MC uncertainty, require separation of NOW from best delay.
    state="STRATEGIES INDETERMINATE"
    if 1 in ks and len(ks)>1:
        j=min((j for j,k in enumerate(ks) if k!=1),key=lambda j:means[j])
        gap=delta[:,j].mean()
        if abs(gap)>tol+2*out[j]["mcse"]:
            state="PIT NOW FAVORED UNDER MODEL" if gap>0 else "STAY OUT FAVORED UNDER MODEL"
    return dict(rows=out,best=out[best_index]["k"],winners=[r["k"] for r in out if r["regret"]<1e-9],
                near=[a["k"] for a in near],window=segments(a["lap"] for a in near if a["lap"] is not None),
                reference=ks[ref],state=state)

def evaluate(s,overrides=None,pace_bands=True):
    p=options(overrides or {})
    def abstain(reason,unsupported=False):
        return dict(state="UNSUPPORTED RACE STATE" if unsupported else "INSUFFICIENT EVIDENCE",reason=reason,rows=[],window=[])
    if "error" in s:return abstain(s["error"])
    if s["track"]!="GREEN":return abstain("The recorded control state is "+s["track"]+". A green-flag loss model cannot price this stop.",True)
    if s["remaining"]<=0:return abstain("No remaining race distance.",True)
    if s["on_pit_boundary"] or not s["compound"] or s["compound"] not in DRY|{"WET","INTERMEDIATE"} or s["age"] is None or s["rain"] is None:return abstain("Pit boundary or unresolved tyre/weather context.")
    if len(s["history"])<5:return abstain("Need five adjacent comparable completed laps for a local trend and residual resampling.")
    new=p["newcompound"]
    if new=="AUTO":new=s["compound"] if legal(s["compounds"]) else ("HARD" if s["compound"]!="HARD" else "MEDIUM")
    ks=alternatives(s,p,new)
    if not ks:return abstain("No feasible plan under the stated set, endurance and dry-compound conditions.")
    empirical=p["pitmode"]!="scenario" and len(s["pit_samples"])>=3
    if p["pitmode"]=="observed" and not empirical:return abstain("Fewer than three comparable completed green-flag pit pairs.")
    fit=estimate(s["history"])
    try:totals,pit,curve,fresh=simulate(s,p,fit,ks,empirical,pace_bands=pace_bands)
    except ValueError as exc:return abstain(str(exc))
    result=summarize(totals,ks,s["remaining"],s["lap"],p["tolerance"])
    base=result["state"]; sens=[]
    for label,key,change in [("Net trend +0.15 s/lap","slope",.15),("Fresh gain +1 s","advantage",1),
                             ("Pit loss +4 s","loss",4),("Traffic +3 s","traffic",3),("Independent lap noise","rho",-p["rho"])]:
        pp={**p,key:p[key]+change}
        if key=="loss" and empirical:
            alt=totals+np.array([4 if k<s["remaining"] else 0 for k in ks])
        else:
            try:alt=simulate(s,pp,fit,ks,empirical)[0]
            except ValueError as exc:
                sens.append(dict(label=label,best=None,window=[],no_stop=False,state="INSUFFICIENT EVIDENCE",reason=str(exc)))
                continue
        v=summarize(alt,ks,s["remaining"],s["lap"],p["tolerance"])
        sens.append(dict(label=label,best=v["best"],window=v["window"],no_stop=s["remaining"] in v["near"],state=v["state"]))
    unstable=any(a["state"]!=base for a in sens)
    if unstable:result["state"]="STRATEGIES INDETERMINATE"
    result.update(reason=("Timing preference changes or loses separation in a sensitivity scenario." if unstable else
        "Expected driver time compared on paired worlds, conditional on green running, a usable set and the stated endurance cap."),
        base_state=base,sensitivity=sens,newcompound=new,trend=fit["trend"],trend_interval=quant(fit["params"][:,1]),level=fit["level"],
        noise=fit["sd"],n=fit["n"],span=fit["span"],curve=curve,fresh_curve=fresh,pit=pit,
        pit_source="Archived green-pair excess" if empirical else "Assumed triangular total loss",
        sample_count=len(s["pit_samples"]),draws=DRAWS,seed=SEED,conditional=True)
    return result
