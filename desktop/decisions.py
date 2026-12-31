"""Driver-time objective with explicit rival actions and bounded rejoin scenarios."""
import numpy as np
from strategy import DEFAULT,SEED,DRAWS,evaluate,estimate,simulate,summarize,options,alternatives,legal
VERSION="desktop-rs123/1.0"

def short_history_preview(s,p):
    """Explicit what-if prior. No fitted local trend or actionable signal."""
    history=s["history"];last=history[-1][2]
    rng=np.random.default_rng(SEED)
    slopes=rng.triangular(-.3,0,.3,DRAWS)
    params=np.column_stack([np.full(DRAWS,last),slopes])
    fit=dict(params=params,sd=1.,span=3)
    new=p["newcompound"]
    if new=="AUTO":new=s["compound"] if legal(s["compounds"]) else ("MEDIUM" if s["compound"]=="HARD" else "HARD")
    ks=alternatives(s,p,new)
    if not ks:return dict(recommendation="INSUFFICIENT EVIDENCE",reason="No feasible set or stint length.",window=[],rows=[])
    costs=simulate(s,p,fit,ks,False)[0]
    result=summarize(costs,ks,s["remaining"],s["lap"],p["tolerance"])
    result.update(recommendation="CONDITIONAL SCENARIO ONLY",reason=f"{len(history)} eligible laps. Anchor {last:.3f} s. Assumed trend triangular −0.3/0/+0.3 s/lap for three laps, then flat; assumed noise SD 1 s. No fitted trend or timing recommendation.")
    return result

def opponent_evidence(field,who,states):
    me=field.last[who];result=[]
    for d,r in field.last.items():
        if d==who:continue
        n=min(me["lap_number"],r["lap_number"])
        if abs(me["lap_number"]-r["lap_number"])>1:continue
        a=field.cross.get((who,n));b=field.cross.get((d,n))
        if a is None or b is None:continue
        pace=states.get(d,{});ours=states.get(who,{})
        if not pace.get("rows") or pace["origin"]!=r["lap_number"]:continue
        if field.unconfirmed.get(d,(None,-1))[1]>=r["lap_end_session_s"] or pace.get("rain")!=ours.get("rain"):continue
        if field.time-r["lap_end_session_s"]>1.5*pace["level"]:continue
        result.append(dict(driver=d,code=r["driver_code"],team=r["team"],stamp=r["lap_end_session_s"],
            common_lap=n,gap=b-a,relative_pace=pace["level"]-ours["level"] if ours.get("rows") else None,
            level=pace["level"],trend=pace["trend"],feasible_laps=[x["lap"] for x in pace["rows"] if x["lap"]],
            window=pace["window"],pit=pace["pit"],lap=r["lap_number"],
            teammate=r["team"]==me["team"]))
    return sorted(result,key=lambda r:abs(r["gap"]))

def compact(model,lap):
    return dict(origin=lap,**{k:model.get(k) for k in ("state","reason","window","best","level","trend","pit","n","rows","newcompound")})

def decision(s,base,peers,settings,interaction,selected_k=None):
    p=options(settings);record=dict(version=VERSION,seed=SEED,origin=s,assumptions=p,
        interaction=interaction,peers=peers,recommendation="INSUFFICIENT EVIDENCE",
        reason=base["reason"],window=[],rows=[],scenarios=[],fork=None,track_state=s["track"])
    if not base["rows"]:return record
    ks=[r["k"] for r in base["rows"]];R=s["remaining"];n=s["lap"]
    fit=estimate(s["history"]);emp=base["pit_source"].startswith("Archived")
    totals=simulate(s,p,fit,ks,emp)[0]
    rival=next(iter(peers),None);mate=next((x for x in peers if x["teammate"]),None)
    # Crossings are compared at one common lap. Relative pace held fixed only
    # over the next two laps. Long-range opponent traffic is unidentified.
    def adjustments(action):
        extra=np.zeros(len(ks));details=[]
        for j,k in enumerate(ks):
            pair=None;queue=0.;traffic=0.
            if k<=2 and k<R:
                if rival:
                    pre=rival["gap"]+(n+k-rival["common_lap"])*rival["relative_pace"]
                    opp_stop=action=="Cover next entry" and n+1 in rival["feasible_laps"]
                    gap_after=pre+(rival["pit"][1] if opp_stop else 0)-base["pit"][1]
                    pair=dict(opponent=rival["code"],gap_after=gap_after,
                              ahead_after=gap_after>0,change=int(gap_after>0)-int(pre>0))
                    if -interaction["train"]<=gap_after<0:traffic=interaction["delay"]
                if mate and n+1 in mate["feasible_laps"] and action=="Cover next entry" and k==1:
                    lead=mate["gap"]+(n+1-mate["common_lap"])*mate["relative_pace"]
                    if -interaction["service"]<lead<=0:queue=interaction["service"]+lead
            extra[j]=queue+traffic;details.append(dict(pair=pair,queue_s=queue,traffic_s=traffic))
        return extra,details
    states=[]
    for action in ("Rival stays out","Cover next entry"):
        extra,detail=adjustments(action)
        sm=summarize(totals+extra,ks,R,n,p["tolerance"])
        record["scenarios"].append(dict(action=action,window=sm["window"],state=sm["state"],
            best=sm["best"],now_interaction=detail[0] if ks[0]==1 else None))
        states.append(sm["state"])
        if action==interaction["action"]:
            record.update(rows=sm["rows"],window=sm["window"],best=sm["best"],reference=sm["reference"],
                          details=detail,diagnostics={k:base[k] for k in ("n","level","trend","trend_interval","newcompound","pit_source","pit","sensitivity")})
            chosen=sm;cost=extra
    if base["state"]=="STRATEGIES INDETERMINATE" or len(set(states+[base["state"]]))>1:
        signal="STRATEGIES INDETERMINATE"
    elif chosen["state"].startswith("PIT NOW"):signal="PIT NOW"
    elif chosen["state"].startswith("STAY OUT"):
        signal="PREPARE TO PIT" if chosen["window"] and chosen["window"][0][0]==n+2 else "STAY OUT"
    else:signal="STRATEGIES INDETERMINATE"
    record["recommendation"]=signal
    record["reason"]=("Competing timings overlap or the timing direction depends on assumptions." if signal=="STRATEGIES INDETERMINATE" else
        "Paired expected remaining time, sensitivity checks and the one-second margin determine timing." if p["tolerance"]==1 else "Timing uses paired expected time and the selected margin.")
    if rival:
        # Compare at one common endpoint after both outlaps. The rival's
        # transport and fresh-set response are scenario assumptions.
        def three_laps(level,slope,k,loss,gain):
            return sum(level+slope*j for j in range(1,k+1))+sum(level-gain+.1*j for j in range(3-k))+loss
        if R>=3 and 1 in ks and 2 in ks:
            record["exchange"]={}
            for name,ours,theirs in [("Undercut",1,2),("Overcut",2,1)]:
                if n+theirs not in rival["feasible_laps"]:continue
                our_time=three_laps(base["level"],base["trend"]+p["slope"],ours,base["pit"][1],p["advantage"])
                shift=n-rival["lap"]
                opp_time=three_laps(rival["level"]+shift*rival["trend"],rival["trend"],theirs,rival["pit"][1],1.5)
                start_gap=rival["gap"]+(n-rival["common_lap"])*rival["relative_pace"]
                record["exchange"][name]=dict(rival=rival["code"],lead_seconds=start_gap+opp_time-our_time,
                    horizon_lap=n+3,assumption="Median pit loss, mean clean pace, clear rejoin and no box queue.")
    if selected_k is not None or signal in ("PIT NOW","PREPARE TO PIT","STAY OUT"):
        k=chosen["best"] if selected_k is None else selected_k
        if k not in ks:raise ValueError("Infeasible fork plan")
        paths=simulate(s,p,fit,ks,emp,path_k=k)
        if k<R:paths[:,k:]+=cost[ks.index(k)]
        record["fork"]=dict(k=k,compound=base["newcompound"],stop=n+k if k<R else None,
            quantiles=np.quantile(paths,[.1,.5,.9],axis=0).T.tolist(),
            mean=paths.mean(axis=0).tolist(),origin_stamp=s["stamp"],origin_lap=n)
    return record

