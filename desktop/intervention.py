"""Paired, origin-only interventions. Times are seconds. Never read the race archive here."""
import numpy as np
from scipy.special import log_ndtr, ndtri_exp
from strategy import legal, summarize, alternatives, DRY
from adaptive import tyre_path, draws, schedule, kernel, reference

SURFACES={"Drying track":"MEDIUM","Wetting track":"INTERMEDIATE","Standing water":"WET"}
def family(c):
    return "DRY" if c in DRY else c

def surface_penalty(compound,target):
    # Uncalibrated crossover stress relative to the suitable tyre family.
    return 0. if family(compound)==family(target) else 4.

def scaled_loss(net,service,factor):
    return (net-service)*factor+service

def queue_delay(arrival_gap,service):
    """Other car's arrival minus ours. Ties assume the teammate receives priority."""
    return np.where(arrival_gap<=0,np.maximum(0,arrival_gap+service),0.)

def opportunity(s):
    if s["session"]=="2025-08-R":return "Monaco · three-stint proxy · protect track position"
    if s["session"]=="2025-23-R":return "Qatar · 25 laps including reported prior use · fresh spares assumed"
    return "Dry compound rule · assumed spares · physical endurance unknown"

def control_card(s,last):
    """A neutralisation changes pit-loss scenarios, never makes stale green pace current."""
    out=dict(track=s["track"],rule=opportunity(s),lane=s.get("lane","UNVERIFIED"),status="UNAVAILABLE")
    if not last or s["track"] not in ("SAFETY CAR","VSC","VSC ENDING") or out["lane"]=="CLOSED":return out
    m=last["model"]
    w=draws(m)
    factor=.55 if s["track"]=="SAFETY CAR" else .75
    cost=scaled_loss(w["loss"],w["service"],factor)
    out.update(status="STRESS ONLY",reference=m["origin"],loss=np.quantile(cost,[.1,.5,.9]).tolist(),
               factor=factor,reason="Neutralisation opportunity · restart pace, queue and exit access unresolved")
    return out

def peer_paths(s,peers,nworlds):
    """Project relative clocks at numbered crossings. No future rival stops in the hold arm."""
    n=s["lap"];R=s["remaining"]
    for q in peers:
        if q["stamp"]>s["stamp"]:raise ValueError("Future peer clock")
        if q["lap"]>n or q["relative_pace"] is None:continue
        rng=np.random.default_rng([4112,int(q["driver"]),n])
        offset=q["stamp"]-s["stamp"];sd=q["sd"]
        inc=rng.normal(q["level"],sd,(nworlds,R+n-q["lap"]))
        if offset<0 and sd>0:
            tail=log_ndtr((q["level"]+offset)/sd)
            inc[:,0]=q["level"]-sd*ndtri_exp(tail+np.log1p(-rng.random(nworlds)))
        if np.any(inc<=0) or np.any(offset+inc[:,0]<=0):continue
        yield q,offset+inc.cumsum(axis=1)[:,n-q["lap"]:]

def rival_trials(s,m,w,paths,compound,interaction):
    """Three crossings, same draws and rival response, intervention vs wait."""
    from adaptive import reference
    if s["remaining"]<3:return []
    n=s["lap"];results=[]
    ks=alternatives(s,m["p"],compound)
    if 1 not in ks or 2 not in ks:return []
    own={k:schedule(m,w,[(n+k,compound)])[:,:3].sum(axis=1) for k in (1,2)}
    for q,path in paths:
        if q["teammate"]:continue
        other=q["forecast"];rw=draws(other)
        c=reference(other)
        rival_choices=[c]+[t for t,z in other["offsets"].items() if t!=c and z[2].startswith("released") and legal(other["used"]+[t])]
        experiments=[("Holds",None,c),("Pits first",1,c),("Covers",2,c)]
        experiments.extend(("Alternate",2,t) for t in sorted(rival_choices[1:]))
        for name,turn,tyre in experiments:
            if turn and n+turn not in q["feasible_laps"]:continue
            # Measured asynchronous origin plus rival stop increment at a shared endpoint.
            gap=path[:,2].copy()
            if turn:
                length=n+3-q["lap"]
                gap+=(schedule(other,rw,[(n+turn,tyre)])[:,:length]-schedule(other,rw,[])[:,:length]).sum(axis=1)
            for k in (1,2):
                if turn==1 and k==1:label="Cover" if q["gap"]>0 else "Same lap"
                elif turn==2 and k==1 and q["gap"]<0:label="Undercut"
                elif turn==1 and k==2 and q["gap"]<0:label="Overcut"
                else:label="Stop" if k==1 else "Wait"
                diff=gap-own[k]
                results.append(dict(rival=q["code"],response=name,compound=tyre if turn else None,
                    our_entry=n+k,endpoint=n+3,purpose=label,mean_gap=float(diff.mean()),
                    ahead=float((diff>0).mean()),delta_vs_other_entry=float((own[3-k]-own[k]).mean()),
                    window_in_laps=(q["window"][0][0]-n if q["window"] else None),worlds=len(diff)))
        # Closest released, identifiable non-teammate is the reference rival.
        break
    return results

def crossovers(s,m,w):
    """Scenario envelope over alternative onset times. No probabilities assigned to paths."""
    R=s["remaining"];out=[]
    if R<3:return out
    for name,c in SURFACES.items():
        if family(c)==family(m["compound"]):continue
        if c=="MEDIUM" and not legal(m["used"]+[c]):c="HARD"
        ks=[k for k in alternatives(s,m["p"],c) if k<R]
        if not ks:continue
        pre=np.cumsum(w["old"],axis=1)
        post=tyre_path(w,c,R)
        total=pre[:,np.array(ks)-1]+w["loss"][:,None]+post.cumsum(axis=1)[:,R-np.array(ks)-1]
        surface=m.get("ctx",{}).get("surface",{})
        # Recent regime disagreement expands the onset set, without assigning pathway odds.
        unsettled=surface.get("transitions",0)>0 or (surface.get("track_change") or 0)!=0
        for start in sorted({2,max(2,R//2)}|({1} if unsettled else set())):
            # Cost for being early or late counts mismatched laps, in seconds.
            diff=total+surface_penalty(m["compound"],c)*np.abs(np.array(ks)-start)
            j=int(diff.mean(axis=0).argmin())
            no=R in alternatives(s,m["p"],c)
            gain=pre[:,-1]+4*(R-start)-diff[:,j] if no else None
            k=ks[j];costs=diff.mean(0)
            def regret(entry):
                return float(costs[ks.index(entry)]-costs[j]) if entry in ks else None
            # An immediate reversal after the first changed lap penalises an early conversion.
            change=np.arange(R)>=start
            swing=np.arange(R)==start
            gainpath=w["old"][:,k:]-post[:,:R-k]+np.where(change[k:],4.,-4.)
            hit=np.flatnonzero(np.cumsum(gainpath.mean(0))>=w['loss'].mean())
            back=pre[:,-1]+4-total[:,j]-4*np.count_nonzero(swing!=(np.arange(R)>=k)) if no else None
            out.append(dict(path=name,onset=s["lap"]+start+1,entry=s["lap"]+k,compound=c,
                conditional_faster=float((gainpath[:,0]>0).mean()),earlier=regret(k-1),later=regret(k+1),
                payback=s['lap']+k+int(hit[0])+1 if len(hit) else None,
                reversal=float(back.mean()) if no else None,vs_no_stop=float(gain.mean()) if no else None))
    return out

def margin_guard(now,wait,margin,flags):
    """Positive delta favors waiting. Require paired time separation AND no worse downside."""
    if flags or len(now)<2:return "STRATEGIES INDETERMINATE"
    delta=now-wait
    guard=margin+1.96*delta.std(ddof=1)/np.sqrt(len(delta))
    if delta.mean() < -guard and np.quantile(delta,.9)<=0:return "PIT NOW"
    if delta.mean() > guard and np.quantile(delta,.1)>=0:return "STAY OUT"
    return "STRATEGIES INDETERMINATE"

def age_stress(age,steps,limit,span,noise):
    """One residual SD per lap at one fitted span outside support, quadratic stress."""
    extra=np.maximum(0,age+np.arange(1,steps+1)-limit)
    return float(noise*((extra/span)**2).sum())

def evaluate(r):
    """Evaluate every legal first-entry alternative with the same conditional worlds."""
    s,m,peers,i=r["origin"],r["model"],r["peers"],r["interaction"]
    w=draws(m);p=m["p"];n=s["lap"];R=s["remaining"];c=r["diagnostics"]["newcompound"]
    N=len(w["gain"]);ks=[x["k"] for x in r["rows"]];K=np.asarray(ks)
    paths=list(peer_paths(s,peers,N))
    prefix=(w["common"]+w["old"]).cumsum(axis=1)
    cum=np.c_[np.zeros(N),w["old"].cumsum(axis=1)]
    new=tyre_path(w,c,R)
    tail=np.c_[np.zeros(N),new.cumsum(axis=1)]
    total=w["common"].sum(axis=1)[:,None]+cum[:,K]+tail[:,R-K]+w["loss"][:,None]*(K<R)
    # Matched in/out excess already includes service, transit and warm-up.
    # A departure clock can be estimated only with released lane-boundary samples.
    pairs=s["pit_samples"]
    clocks=[x["exit_offset"] for x in pairs if x.get("exit_offset") is not None]
    offset=float(np.median(clocks)) if len(clocks)>=3 else None
    if paths and i["action"]=="Cover next entry":
        q,path=paths[0]
        if n+1 in q["feasible_laps"]:
            # Scenario-only rival commitment at the next entry. Preserve the
            # independent response trials on the original hold paths below.
            paths[0]=(q,path+draws(q["forecast"])["loss"][:,None])
    mate=next(((q,path) for q,path in paths if q["teammate"]),None)
    info=[];queues=[];charges=[]
    for j,k in enumerate(ks):
        issue=[]
        if s["age"]+k>s["age_exposure"].get(s["compound"],0) or (k<R and R-k>s["age_exposure"].get(c,0)):
            issue.append("age extrapolation")
        if k<R and c!=s["compound"] and not m["offsets"][c][2].startswith("released"):
            issue.append("compound transport")
        penalty=age_stress(s["age"],k,s["age_exposure"].get(s["compound"],0),m["span"],m["sd"])
        if k<R:penalty+=age_stress(0,R-k,s["age_exposure"].get(c,0),m["span"],m["sd"])
        item=dict(k=k,flags=issue,entry=None if k==R else n+k,nonlinear_seconds=penalty)
        queue=np.zeros(N);traffic=np.zeros(N)
        if k<R:
            entry=prefix[:,k-1]
            if mate and any(lo<=n+k<=hi for lo,hi in mate[0]["window"]):
                q,path=mate
                arrival=path[:,k-1]-entry
                service=draws(q["forecast"])["service"]
                if service.any() and w["service"].any():
                    queue=queue_delay(arrival,service)
                    item.update(mate=q["code"],arrival=float(np.median(arrival)),queue=float(queue.mean()),
                                queued=float((queue>0).mean()),priority_cost=float(queue_delay(-arrival,w["service"]).mean()))
                else:issue.append("box timing unknown")
            if offset is not None:
                item["pit_exit_s"]=float(s["stamp"]+np.median(entry+queue)+offset)
                item["pit_entry_s"]=item["pit_exit_s"]-float(np.median([x["lane"] for x in pairs]))
            if paths:
                # Net time is evaluated at the out-lap line, not the physical pit exit.
                ours=entry+w["loss"]+queue+w["common"][:,k]+new[:,0]
                gaps=np.stack([path[:,k]-ours for q,path in paths])
                ahead=gaps<0
                caught=((gaps>=-i["train"]) & ahead).any(axis=0)
                traffic=i["delay"]*caught
                rank=1+ahead.sum(axis=0)
                lost=(ahead.sum(axis=0)>sum(q["gap"]<0 for q,_ in paths))
                med=np.median(gaps,axis=1)
                item.update(position=np.quantile(rank,[.1,.5,.9],method="inverted_cdf").tolist(),
                    ahead=[q["code"] for (q,_),v in zip(paths,med) if v<0],
                    behind=[q["code"] for (q,_),v in zip(paths,med) if v>=0],
                    traffic=float(caught.mean()),clean=float((~caught).mean()),lost=float(lost.mean()),
                    train=float((((gaps>=-i["train"]) & ahead).sum(axis=0)>=2).mean()),
                    delay=float(traffic.mean()))
            else:issue.append("rejoin unknown")
        queues.append(queue);charges.append(traffic)
        total[:,j]+=queue+traffic
        info.append(item)
    result=summarize(total,ks,R,n,p["tolerance"])
    # Non-dominated under mean and reference-relative downside, and (where
    # observed for both alternatives) crossing-order exposure and box delay.
    for a,item in zip(result["rows"],info):
        a["rejoin"]=item
        item["front"]=not any(b["mean"]<=a["mean"] and b["downside"]<=a["downside"]
            and b["mean"]<a["mean"] and t.get("lost",0)<=item.get("lost",0)
            and t.get("queue",0)<=item.get("queue",0) and (("lost" in item)==("lost" in t))
            for b,t in zip(result["rows"],info))
    stress_best=min(zip(result["rows"],info),key=lambda z:z[0]["mean"]+z[1]["nonlinear_seconds"])[0]["k"]
    prev=r["recommendation"]
    r.update(result)
    best=ks.index(r["best"]);selected=info[best];flags=list(selected["flags"])
    if stress_best!=ks[best]:flags.append("nonlinear wear sensitivity")
    if not m["shared_known"]:flags.append("shared trend unresolved")
    if s["session"]=="2025-08-R" and ks[best]<R:
        flags.append("Monaco position recovery unverified")
    if s["session"]=="2025-23-R":flags.append("set inventory assumed")
    if s.get("lane")!="OPEN":flags.append("pit access assumed")
    if not paths or len(paths)<s.get("roster_size",1)-1:flags.append("partial field")
    if 1 in ks and len(ks)>1:
        a=ks.index(1);b=min((idx for idx,k in enumerate(ks) if k>1),key=lambda x:result["rows"][x]["mean"])
        flags.extend(info[a]["flags"]+info[b]["flags"])
        choice=margin_guard(total[:,a],total[:,b],p["tolerance"],flags)
        delta=total[:,a]-total[:,b]
        contrast=dict(mean=float(delta.mean()),p90=float(np.quantile(delta,.9)),mcse=float(delta.std(ddof=1)/np.sqrt(N)),wait=ks[b])
    else:choice="STRATEGIES INDETERMINATE";contrast=None
    if choice!=prev:choice="STRATEGIES INDETERMINATE"
    if len(ks)==1 and ks[0]==1 and (s["age"]+1==p["maxage"] or not legal(m["used"])):
        choice="COMPLIANCE STOP · CONDITIONAL"
    flags=list(dict.fromkeys(flags))
    reasons=[]
    if not legal(m["used"]) or m["age"]+R>p["maxage"]:reasons.append("Compliance required before finish")
    if selected.get("queued",0)>0:reasons.append("Shared-box conflict")
    if c!=s["compound"] and family(c)!=family(s["compound"]) and ks[best]<R:reasons.append("Crossover scenario")
    if ks[best]<R and not reasons:reasons.append("Performance scenario")
    if ks[best]==R:reasons.append("Stay out feasible")
    if selected.get("traffic",0)>0:reasons.append("Rejoin traffic")
    rival=rival_trials(s,m,w,paths if i["action"]!="Cover next entry" else list(peer_paths(s,peers,N)),c,i)
    r["recommendation"]=choice
    r["reason"]=(" · ".join(reasons)+". "+("Hold judgement — "+", ".join(flags) if flags else "Paired time and downside screen."))
    r["pit_intel"]=dict(reasons=reasons,limits=flags,rule=opportunity(s),field=len(paths)+1,worlds=N,
        access=s.get("lane"),selected=selected,contrast=contrast,rival=rival,weather=crossovers(s,m,w),
        phases=dict(pairs=len(pairs),lane=float(np.median([x["lane"] for x in pairs])) if pairs else None,
                    outlap=float(np.median([x["outlap_excess"] for x in pairs])) if pairs else None,
                    entry=float(np.median([x["inlap_excess"] for x in pairs])) if pairs else None,
                    return_pace="UNIDENTIFIED",warmup="EMBEDDED"),
        stress_entry=stress_best+n if stress_best<R else None,exposure=s["age_exposure"],local=m["local"],span=m["span"],shared=m["shared"] if m["shared_known"] else None,
        teammate=mate[0]["code"] if mate else None,team_window=mate[0]["window"] if mate else [],
        stress={label:float(np.mean(scaled_loss(w["loss"],w["service"],factor))) for label,factor in [("Green",1.),("SC",.55),("VSC",.75)]})
    return queues,charges
