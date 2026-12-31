"""Origin-only pace model and one-stop planning kernel shared by live and simulated cars."""
import math
import numpy as np
from replay import latest, same_clear
from strategy import DRY,SEED,DEFAULT,estimate,alternatives,legal,summarize

COMPOUNDS=("SOFT","MEDIUM","HARD","INTERMEDIATE","WET")
WORLDS=192

def fresh(field,d,m,now):
    if not m or d not in field.last or not m.get("level"):return False
    if "race_control_messages" in field.feeds:
        from timing import pit_access
        start=next((r["Time"] for r in field.feeds["session_status"]["rows"] if r["Status"]=="Started"),None)
        if pit_access(field.feeds["race_control_messages"]["rows"],start,now)=="CLOSED":return False
    last=field.last[d]
    wx=field.feeds["weather_data"]["rows"]
    w=latest(wx,now,["Rainfall","TrackTemp"])
    start=last["lap_end_session_s"]
    if not w or not same_clear(field.feeds["track_status"]["rows"],start,now):return False
    if any(v["Rainfall"]!=m.get("rain") for v in wx if start<v["Time"]<=now):return False
    return (m["origin"]==last["lap_number"] and now-last["lap_end_session_s"]<=m["level"] and
            field.unconfirmed.get(d,(None,-1))[1]<last["lap_end_session_s"] and field.track()=="GREEN" and
            now-w.get("Time",-1e9)<=120 and m.get("rain")==w.get("Rainfall"))

def context(s,peers):
    """Match consecutive numbered-lap changes, one summary per other driver."""
    history=s["history"];ns={h[0] for h in history[1:]};levels={};peer_ages={};changes=[];conditions=[]
    for p in peers:
        h=p["history"];compound=p["compound"]
        if not h or p["stamp"]>s["stamp"] or p["rain"]!=s["rain"]:continue
        # Same lap or previous crossing, same reported weather. Driver levels remain confounded.
        if h[-1][0] in (s["lap"],s["lap"]-1):
            levels.setdefault(compound,[]).append(float(h[-1][2]))
            peer_ages.setdefault(compound,[]).append(h[-1][1])
            conditions.append(dict(driver=p["driver"],lap=p["lap"],stamp=p["stamp"],compound=compound,
                temperature=p.get("temperature"),previous_sets=p.get("compounds",[])))
        if compound!=s["compound"]:continue
        ds=[b[2]-a[2] for a,b in zip(h,h[1:]) if b[0] in ns and b[0]==a[0]+1]
        if ds:changes.append(float(np.median(ds)))
    shared=float(np.median(changes)) if len(changes)>=2 else None
    offsets={}
    for c in COMPOUNDS:
        group=levels.get(c,[]);anchor=levels.get(s["compound"],[])
        if c==s["compound"]:offsets[c]=[0.,0.,"reference set type"]
        elif len(group)>=2 and len(anchor)>=2:
            diff=np.subtract.outer(group,anchor).ravel()
            offsets[c]=[float(np.median(diff)),float(np.quantile(diff,.9)-np.quantile(diff,.1))/2,"released field contrast; driver and age confounded"]
        else:offsets[c]=[0.,1. if c in DRY and s["compound"] in DRY else 4.,"symmetric crossover stress only"]
    return dict(shared=shared,driver_changes=changes,groups={k:len(v) for k,v in levels.items()},offsets=offsets,field_context=conditions,peer_ages=peer_ages)

def model(s,ctx,p):
    fit=estimate(s["history"]);shared=ctx["shared"] or 0.
    rubber=ctx.get("rubber") if p.get("pitmode")!="scenario" else None
    offsets={c:list(x) for c,x in ctx["offsets"].items()}
    common_draws=ctx["driver_changes"]
    if rubber is not None:
        from tyres import curve
        profile=rubber.get(s["compound"])
        if profile:
            gain=float(curve(profile,s["age"])[0]-curve(profile,1)[0])
            p=dict(p,advantage=gain)
            # Keep only the non-reset component in the calendar term.
            rate=max(0.,profile["late" if s["age"]>profile["pivot"] else "early"][0])
            common_draws=[x-rate for x in common_draws]
            shared=float(np.median(common_draws)) if common_draws else min(0.,fit["trend"])
        # Compare a fresh set to the field at its observed age.
        for c,ages in ctx.get("peer_ages",{}).items():
            if c!=s["compound"] and c in rubber and offsets[c][2].startswith("released"):
                offsets[c][0]-=float(np.median(curve(rubber[c],ages)[0]))
    ctx=dict(ctx,driver_changes=common_draws)
    return dict(rubber=rubber,session=s.get("session"),level=fit["level"],own=fit["trend"],sd=fit["sd"],shared=shared,
        shared_known=ctx["shared"] is not None,local=fit["trend"]-shared,
        span=max(1.,fit["span"]),level_band=np.quantile(fit["params"][:,0],[.1,.9]).tolist(),
        slope_band=np.quantile(fit["params"][:,1],[.1,.9]).tolist(),origin=s["lap"],distance=s["distance"],
        age=s["age"],compound=s["compound"],used=s["compounds"],offsets=offsets,rain=s["rain"],
        temperature=s["temperature"],peers=len(ctx["driver_changes"]),ctx=ctx,p=dict(p),crew=s.get("crew"),
        age_exposure=dict(s.get("age_exposure",{})),
        pit_values=[x["total"] for x in s["pit_samples"]])

def kernel(u,span):
    """Integral of a local slope whose persistence decays over one observed age span."""
    return -span*np.expm1(-np.asarray(u)/span)

def reference(m):
    c=m["compound"]
    return c if legal(m["used"]) else ("MEDIUM" if c=="HARD" else "HARD")

def draws(m,N=WORLDS,stress=1.):
    rng=np.random.default_rng(SEED);R=m["distance"]-m["origin"];p=m["p"]
    slope=rng.uniform(*m["slope_band"],N)
    shared_draw=rng.choice(m["ctx"]["driver_changes"],N) if m["shared_known"] else np.full(N,m["shared"])
    level=rng.uniform(*m["level_band"],N)
    noise=rng.normal(0,m["sd"],(N,R))
    for j in range(1,R):noise[:,j]=p["rho"]*noise[:,j-1]+math.sqrt(1-p["rho"]**2)*noise[:,j]
    span=m["span"]*stress;t=np.arange(1,R+1)
    common=level[:,None]+shared_draw[:,None]*kernel(t,span)+noise
    old=(slope-shared_draw+p["slope"])[:,None]*kernel(t,span)
    empirical=len(m["pit_values"])>=3 and p["pitmode"]!="scenario"
    loss=rng.choice(m["pit_values"],N) if empirical else p["loss"]*rng.triangular(.75,1,1.25,N)
    gain=p["advantage"]+rng.triangular(-1,0,1,N)
    age=rng.triangular(-.1,.1,.3,N)
    if m.get("session") and p.get("pitmode")!="scenario":
        # Retain the fitted block-bootstrap spread rather than assuming a
        # universal warm tyre bonus. No identification of physical wear.
        if m["shared_known"]:
            gain=(slope-shared_draw)*kernel(min(m["age"],m["span"]),m["span"])
            age=slope-shared_draw
        else:
            gain=np.zeros(N)
    shifts={c:m["offsets"][c][0]+m["offsets"][c][1]*rng.uniform(-1,1,N) for c in COMPOUNDS}
    worlds=dict(common=common,old=old,loss=loss,gain=gain,age=age,shifts=shifts,span=span)
    if m.get("crew"):
        from pitcrew import pit_worlds
        for i in range(3):
            total,service,label=pit_worlds(m["crew"],p,N,i)
            worlds["loss"+(str(i+1) if i else "")]=total
            worlds["service"+(str(i+1) if i else "")]=service
        worlds["loss_basis"]=label
    if m.get("rubber") is not None:
        from tyres import simulate
        simulate(m,worlds,rng,R,N)
    return worlds

def tyre_path(w,c,R):
    if "fresh" in w:return w["fresh"][c]
    return (-w["gain"]+w["shifts"][c])[:,None]+w["age"][:,None]*kernel(np.arange(R),w["span"])

def traffic(k,peers,loss,action,interaction,n):
    if k>2 or not peers:return 0.
    q=peers[0];lead=q["gap"]+(n+k-q["common_lap"])*q["relative_pace"]
    cover=action=="Cover next entry"
    if cover and n+1 in q["feasible_laps"]:lead+=q["pit"][1]
    lead-=loss;extra=interaction["delay"] if -interaction["train"]<=lead<0 else 0.
    mate=next((x for x in peers if x["teammate"]),None)
    if mate and k==1 and cover and n+1 in mate["feasible_laps"]:
        arrival=mate["gap"]+(n+1-mate["common_lap"])*mate["relative_pace"]
        if -interaction["service"]<arrival<=0:extra+=interaction["service"]+arrival
    return extra

def schedule(m,w,stops,extra=None,env=None):
    """Realized lap charges for a prespecified list of (absolute inlap, new compound)."""
    out=w["common"].copy();N,R=out.shape
    if env is not None:out+=env["delay"]
    extra=extra or {};entry=0;compound=None
    stops=dict(stops);visit=0
    for t in range(R):
        out[:,t]+=w["old"][:,t] if compound is None else w["fresh"][compound][:,t-entry] if "fresh" in w else -w["gain"]+w["shifts"][compound]+w["age"]*kernel(t-entry,w["span"])
        lap=m["origin"]+t+1
        if lap in stops:
            suffix=str(visit+1) if visit else ""
            total=w.get("loss"+suffix,w["loss"])
            service=w.get("service"+suffix,0.)
            out[:,t]+=(total-service)*(env["pit_factor"][t] if env else 1)+service+extra.get(lap,0)
            visit+=1
            entry=t+1;compound=stops[lap]
    return out

def candidates(s,m,w,compound,peers,interaction):
    p=m["p"];R=s["remaining"];ks=alternatives(s,p,compound);n=s["lap"]
    if not ks:return None
    total=w["common"].sum(axis=1);N=len(total);z=np.zeros((N,1))
    pre=np.column_stack((z,w["old"].cumsum(axis=1)))
    new=tyre_path(w,compound,R)
    post=np.column_stack((z,new.cumsum(axis=1)))
    costs=np.stack([total+pre[:,k]+post[:,R-k]+(w["loss"]+traffic(k,peers,float(np.median(w["loss"])),interaction["action"],interaction,n)+p["traffic"]*min(1,max(0,R-k-1)/3) if k<R else 0) for k in ks],axis=1)
    return summarize(costs,ks,R,n,p["tolerance"])

def plan(s,base,ctx,peers,p,interaction):
    m=model(s,ctx,p);w=draws(m)
    c=reference(m) if p["newcompound"]=="AUTO" else p["newcompound"]
    if p["newcompound"]=="AUTO":
        # Only transport a different compound as the central scenario if its
        # complete observed contrast band favors it and that plan is feasible.
        eligible=[alt for alt,(mid,half,basis) in m["offsets"].items()
                  if basis.startswith("released") and mid+half<0 and
                  any(k<s["remaining"] for k in alternatives(s,p,alt))]
        if eligible:c=min(eligible,key=lambda alt:m["offsets"][alt][0])
    sm=candidates(s,m,w,c,peers,interaction)
    if not sm:return None
    stress=[]
    for label,worlds,action in [("Half persistence",draws(m,stress=.5),interaction["action"]),
          ("Double persistence",draws(m,stress=2.),interaction["action"]),
          ("Rival covers",w,"Cover next entry"),("Rival holds",w,"Rival stays out")]:
        v=candidates(s,m,worlds,c,peers,{**interaction,"action":action})
        stress.append(dict(label=label,window=v["window"],state=v["state"],best=v["best"]))
    signal=sm["state"]
    if any(x["state"]!=signal for x in stress):signal="STRATEGIES INDETERMINATE"
    elif signal.startswith("PIT NOW"):signal="PIT NOW"
    elif signal.startswith("STAY OUT"):signal="PREPARE TO PIT" if sm["best"]==2 else "STAY OUT"
    comps={}
    for alt in COMPOUNDS:
        a=sm if alt==c else candidates(s,m,w,alt,peers,interaction)
        if a:
            stops=[x for x in a["rows"] if x["lap"] is not None]
            if stops:
                x=min(stops,key=lambda r:r["mean"])
                comps[alt]=dict(lap=x["lap"],mean=x["mean"],quantiles=x["quantiles"],basis=m["offsets"][alt])
    return m,sm,signal,stress,comps,c

