"""Adaptive simulated driver. This module accepts only a fork-time model and scenario arrays."""
import numpy as np
from adaptive import COMPOUNDS,WORLDS,draws,kernel,traffic
from strategy import legal

class NoContinuation(ValueError):
    """The assumed set and endurance limits leave a world without a legal finish."""

def environment(m,stress=False):
    R=m["distance"]-m["origin"];rain=np.full(R,bool(m["rain"]));factor=np.ones(R);delay=np.zeros(R)
    if stress and R>=4:
        halfway=R//2;rain[halfway:]=~rain[halfway:]
        factor[halfway:halfway+2]=.65;delay[halfway:halfway+2]=25.
    return dict(rain=rain,pit_factor=factor,delay=delay)

def weather_cost(c,rain,initial_rain):
    # Stress only for changed rain regime. Rainfall observations do not measure surface grip.
    if rain==initial_rain:return 0.
    return (4. if c in ("SOFT","MEDIUM","HARD") else -2.) if rain else (3. if c in ("INTERMEDIATE","WET") else -1.)

def rollout(m,peers,interaction,env,fixed=None,w=None):
    w=draws(m) if w is None else w
    N,R=w["common"].shape;start=m["origin"];p=m["p"];span=w["span"]
    costs=np.zeros((N,R));entry=np.full(N,-1);sets=np.zeros(N,int);delta=np.zeros(N)
    # Unknown earlier sets cannot provide credit for a mandatory tyre specification.
    known={c for c in m["used"] if c in COMPOUNDS}
    current=np.full(N,COMPOUNDS.index(m["compound"]))
    used=np.full(N,sum(1<<COMPOUNDS.index(c) for c in known),int)
    allowed=np.array([legal([c for j,c in enumerate(COMPOUNDS) if mask>>j&1]) for mask in range(32)])
    events=[];counts=np.zeros(R,int);pid=np.arange(N);g=kernel(np.arange(R+2),span)
    curves=None
    if "fresh" in w:
        from tyres import template
        curves=np.stack([template(m,c,np.arange(1,R+1))[0] for c in COMPOUNDS])
        current_path=template(m,m["compound"],m["age"]+np.arange(1,R+1))[0]
        realised=np.stack([w["fresh"][c] for c in COMPOUNDS])
    fixed=dict(fixed or {}) if fixed is not None else None
    from execution import route,next_plan,command_at
    if m.get("managed_version") and "command" not in m:raise NoContinuation("Missing committed action")
    bound=fixed is None and "command" in m
    plans=[route(m,"Adaptive")]*N if bound else None
    # The unchanged green arm uses exactly the same paired rejoin and
    # queue draws as the inspector, including second and third entries.
    fees=None
    if "command" in m and np.all(env["pit_factor"]==1) and np.all(env["rain"]==m["rain"]) and not np.any(env["delay"]):
        from planner import price
        from intervention import peer_paths
        stops=sorted(fixed.items()) if fixed is not None else m["command"]["stops"]
        origin=dict(lap=start,remaining=R,age=m["age"],compound=m["compound"],rain=m["rain"],
                    compounds=m["used"],session=m.get("session"),stamp=m.get("stamp",0.))
        if not peers or "stamp" in m:
            paths=list(peer_paths(origin,peers,N))
            if paths and interaction["action"]=="Cover next entry":
                q,path=paths[0]
                if start+1 in q["feasible_laps"]:paths[0]=(q,path+draws(q["forecast"],N)["loss"][:,None])
            fees={}
            price(origin,m,w,paths,interaction,[[(n-start,c) for n,c in stops]],fees)
    for t in range(R):
        remaining=R-t;old=entry<0;age=np.where(old,m["age"]+t,t-entry)
        seen_rain=m["rain"] if t==0 else bool(env["rain"][t-1])
        seen_factor=1. if t==0 else env["pit_factor"][t-1]
        seen_factor=float(seen_factor)
        phase=np.where(old,0,t-entry)
        if bound:
            target=("INTERMEDIATE" if seen_rain else "MEDIUM") if seen_rain!=m["rain"] else None
            if (target or seen_factor!=1.) and t:
                movement=float(np.mean(w["loss"]-w.get("service",0.)))
                plans=[next_plan(m,plan,start+t,int(sets[i]),"Adaptive",float(delta[i]),target,seen_factor,movement)
                       for i,plan in enumerate(plans)]
            if any(plan is None for plan in plans):raise NoContinuation("No legal continuation")
            changes=[command_at(plan,start+t) for plan in plans]
            pit=np.array([c is not None for c in changes])
            choice=np.array([COMPOUNDS.index(c) if c else 0 for c in changes])
            planlap=[next((a for a,b in plans[0] if a>start+t),-1)]
        elif fixed is None:
            # Each world sees its own last simulated clean-pace innovation.
            # For planning, future innovations have zero mean; no access to future scenario observations.
            j=np.arange(1,remaining+1)
            levels=np.array([x[0] for x in m["offsets"].values()])
            current_offset=np.array([m["offsets"][c][0]+weather_cost(c,seen_rain,m["rain"]) for c in COMPOUNDS])[current]
            oldpace=np.where(old[:,None],(m["local"]+p["slope"])*g[t+j],
                -p["advantage"]+current_offset[:,None]+.1*kernel(phase[:,None]+j-1,span))
            if curves is not None:
                oldpace=np.where(old[:,None],current_path[t:]+p["slope"]*(t+j),
                    curves[current[:,None],phase[:,None]+j-1]+(current_offset-levels[current])[:,None])
            oldpace+=np.where(old,np.array([weather_cost(c,seen_rain,m["rain"]) for c in COMPOUNDS])[current],0.)[:,None]
            oldpace+=delta[:,None]*(p["rho"]**j)
            pre=np.cumsum(oldpace,axis=1)
            no=allowed[used] & (age+remaining<=p["maxage"]) & p["finish"]
            wait=np.where(no,pre[:,-1],np.inf);now=np.full(N,np.inf);choice=current.copy();planlap=np.full(N,-1)
            best=wait.copy()
            mandatory=[];wear=[]
            for ci,c in enumerate(COMPOUNDS):
                # Other-compound offsets are conditional transport scenarios; a tied option does not displace the current set.
                shift=m["offsets"][c][0]+weather_cost(c,seen_rain,m["rain"])
                fresh=-p["advantage"]+shift+.1*g[:remaining]
                if curves is not None:fresh=curves[ci,:remaining]+weather_cost(c,seen_rain,m["rain"])
                post=np.r_[0.,np.cumsum(fresh)]
                k=j[:-1]
                if not len(k):continue
                booked_service=w.get("service",0.)
                burden=float(np.median((w["loss"]-booked_service)*seen_factor+booked_service))
                a=pre[:,:-1]+post[remaining-k]+burden
                if t<2:
                    for z in range(min(len(k),2-t)):
                        a[:,z]+=traffic(t+int(k[z]),peers,burden,interaction["action"],interaction,start)
                identifiable=(c==m["compound"] or c==m.get("first_compound") or
                    m["offsets"][c][2].startswith("released") or seen_rain!=m["rain"] or
                    (c in ("MEDIUM","HARD") and not legal(m["used"])))
                feasible=(age[:,None]+k<=p["maxage"]) & (remaining-k<=p["maxage"]) & allowed[used|(1<<ci)][:,None] & (sets[:,None]<2) & p["inventory"] & identifiable
                a=np.where(feasible,a,np.inf)
                if curves is not None and not no.all():
                    from tyres import duration_stress
                    h=m['age']+t
                    exposure=duration_stress(m,m['compound'],h,k)
                    if not old.all():
                        exposure=np.tile(exposure,(N,1))
                        for ix,kind in enumerate(COMPOUNDS):
                            inside=(~old)&(current==ix)
                            if inside.any():exposure[inside]=duration_stress(m,kind,age[inside,None],k)
                    mandatory.append(a)
                    wear.append(exposure+duration_stress(m,c,0,remaining-k))
                if len(k)>1:wait=np.minimum(wait,np.min(a[:,1:],axis=1))
                improve=a[:,0]<now
                choice=np.where(improve,ci,choice);now=np.minimum(now,a[:,0])
                kk=np.argmin(a,axis=1);cost=a[pid,kk];planlap=np.where(cost<best,start+t+kk+1,planlap);best=np.minimum(best,cost)
            pit=np.isfinite(now) & (now+p["tolerance"]<wait)
            if mandatory:
                from tyres import regret
                width=remaining-1
                values=np.concatenate(mandatory,axis=1)
                quality=regret(values,np.concatenate(wear,axis=-1))
                winner=quality.argmin(1);turn=winner%width
                choice=np.where(no,choice,winner//width)
                planlap=np.where(no,planlap,start+t+turn+1)
                pit=np.where(no,pit,turn==0)
            if m.get("session")=="2025-08-R":
                # No verified ability to recover position on this circuit.
                pit &= (~no | (seen_rain!=m["rain"]) | (seen_factor<1.))
            if m.get("session") and seen_rain==m["rain"] and seen_factor==1.:
                # An elective stop outside observed support remains a scenario.
                exposure=np.array([m["age_exposure"].get(c,0) for c in COMPOUNDS])[choice]
                pit &= ~no | (remaining-1<=exposure)
            if t==0 and "first_action" in m:
                pit[:]=m["first_action"] in ("PIT NOW","BOX NOW","COVER RIVAL","UNDERCUT OPPORTUNITY") or not np.isfinite(wait).any()
                choice[:]=COMPOUNDS.index(m["first_compound"])
                planlap[:]=m.get("first_plan") or -1
            # An unavailable expiry path is reported, never assigned zero cost.
            if not np.isfinite(best).all():raise NoContinuation("No feasible continuation for every simulation world")
        else:
            new=fixed.get(start+t+1);pit=np.full(N,new is not None);choice=np.full(N,COMPOUNDS.index(new) if new else 0);planlap=np.full(N,-1)
        if np.any(age+1>p["maxage"]):raise NoContinuation("Tyre mileage limit reached")
        shifts=np.stack([w["shifts"][c] for c in COMPOUNDS])[current,pid]
        adjustment=np.where(old,w["old"][:,t],-w["gain"]+shifts+w["age"]*kernel(phase,span))
        if curves is not None:adjustment=np.where(old,w["old"][:,t],realised[current,pid,phase])
        wx=np.array([weather_cost(c,bool(env["rain"][t]),m["rain"]) for c in COMPOUNDS])[current]
        base=w["common"][:,t]+adjustment+wx
        total=np.where(sets>=2,w.get("loss3",w["loss"]),np.where(sets>0,w.get("loss2",w["loss"]),w["loss"]))
        service=np.where(sets>=2,w.get("service3",0.),np.where(sets>0,w.get("service2",0.),w.get("service",0.)))
        loss=(total-service)*env["pit_factor"][t]+service
        extra=traffic(t+1,peers,float(np.median(loss)),interaction["action"],interaction,start)
        charge=fees.get(start+t+1,0.) if fees is not None else extra
        lap=base+env["delay"][t]+pit*(loss+charge)
        if np.any(lap<=0):raise ValueError("Nonpositive simulated duration")
        costs[:,t]=lap
        # Innovation estimate uses this completed simulated lap only, with pit/control charges removed.
        expected=m["level"]+m["shared"]*g[t+1]+np.where(old,m["local"]*g[t+1],-p["advantage"]+np.array([m["offsets"][c][0] for c in COMPOUNDS])[current]+.1*kernel(phase,span))+wx
        if curves is not None:expected=m["level"]+m["shared"]*g[t+1]+np.where(old,current_path[t]+p["slope"]*(t+1),curves[current,phase])+wx
        delta=base-expected
        counts[t]=pit.sum()
        gaps={}
        if bound or t<2:
            for rival in peers:
                gap=rival["gap"]+(start-rival["common_lap"])*rival["relative_pace"]
                peer_time=(t+1)*rival["level"]+env["delay"][:t+1].sum()
                if interaction["action"]=="Cover next entry" and start+1 in rival["feasible_laps"]:
                    peer_time+=rival["pit"][1]*env["pit_factor"][0]
                gaps[rival["code"]]=float(gap+peer_time-costs[0,:t+1].sum())
        events.append(dict(lap=start+t+1,planned=int(planlap[0]) if planlap[0]>=0 else None,
             executed=COMPOUNDS[choice[0]] if pit[0] else None,compound=COMPOUNDS[current[0]],age=int(age[0]+1),
             stint=int(sets[0]+m.get("stint",1)),time=float(lap[0]),elapsed=float(costs[0,:t+1].sum()),
             subfield_position=1+sum(v<0 for v in gaps.values()) if gaps else None,
             peer_delta_s=float(np.asarray(charge).flat[0]) if pit[0] else 0.,projected_crossing_gaps_s=gaps))
        current=np.where(pit,choice,current);used|=np.where(pit,1<<choice,0)
        entry=np.where(pit,t+1,entry);sets+=pit
    if not allowed[used].all():raise NoContinuation("Compound rule not met")
    return costs.cumsum(axis=1),events,counts

def freeze_branch(m,peers,interaction,stamp):
    env=environment(m);curves,events,counts=rollout(m,peers,interaction,env)
    return dict(model=m,peers=peers,interaction=interaction,origin_stamp=stamp,origin_lap=m["origin"],events=events,
        quantiles=np.quantile(curves,[.1,.5,.9],axis=0).T.tolist(),mean=curves.mean(axis=0).tolist(),
        stop_counts=counts.tolist(),worlds=len(curves),scenario="Origin weather and green running; contingent replanning at each simulated crossing.")

def released_environment(field,rows,m):
    """Post-race common lap-indexed scenario. Both cars receive identical external exposures."""
    from replay import latest
    status=field.feeds["track_status"]["rows"]
    weather=field.feeds["weather_data"]["rows"]
    env=environment(m)
    for t,lap in enumerate(range(m["origin"]+1,m["distance"]+1)):
        a=rows[lap-1]["lap_end_session_s"];b=rows[lap]["lap_end_session_s"]
        if b<=a:return None,"Crossing clock unavailable"
        start=latest(status,a,["Status"]);wx=latest(weather,b,["Rainfall","TrackTemp"])
        if not start or not wx or b-wx["Time"]>120 or not isinstance(wx["Rainfall"],bool):
            return None,f"Control or weather unverified at L{lap}"
        boundaries=[a]+sorted({v["Time"] for v in status if a<v["Time"]<b})+[b]
        for left,right in zip(boundaries,boundaries[1:]):
            row=latest(status,left,["Status"]);code=row and row["Status"]
            if code not in ("1","2","4","6","7"):return None,f"Unmodelled interruption at L{lap}"
            exposure=(right-left)/(b-a)
            if code=="4":
                env["pit_factor"][t]-=.35*exposure;env["delay"][t]+=25*exposure
            if code in ("6","7"):
                env["pit_factor"][t]-=.2*exposure;env["delay"][t]+=15*exposure
        env["rain"][t]=wx["Rainfall"]
    return env,"Observed rain and control by historical lap index; SC/VSC time and pit factors are scenario assumptions. Local yellow delay unknown."

def observed_schedule(field,driver,branch):
    if not branch:return dict(status="UNAVAILABLE",reason="No supported fork")
    m=branch["model"];n=m["origin"];end=m["distance"];rows={x["lap_number"]:x for x in field.laps if x["driver_number"]==driver}
    missing=[l for l in range(n,end+1) if l not in rows]
    if missing:return dict(status="UNAVAILABLE",reason="Unconfirmed laps in matched horizon: "+str(missing),missing=missing)
    if rows[n]["lap_end_session_s"]!=branch["origin_stamp"] or max(rows)!=end:
        return dict(status="UNAVAILABLE",reason="Distance or origin mismatch")
    stops={}
    for l in range(n+1,end+1):
        r=rows[l]
        if r["is_inlap"] is None or r["is_outlap"] is None:return dict(status="UNAVAILABLE",reason=f"Pit evidence unknown at L{l}")
        if r["is_inlap"]:
            b=rows.get(l+1)
            if not b or not b["is_outlap"] or b["compound"] not in COMPOUNDS:return dict(status="UNAVAILABLE",reason=f"Unbound replacement at L{l}")
            stops[l]=b["compound"]
        if r["is_outlap"] and l-1 not in stops:return dict(status="UNAVAILABLE",reason=f"Unbound pit exit at L{l}")
        if (r["compound"]!=rows[l-1]["compound"] or r["stint_number"]!=rows[l-1]["stint_number"]) and not r["is_outlap"]:return dict(status="UNAVAILABLE",reason=f"Unresolved set transition at L{l}")
    # Both arms face identical resource and distance constraints.
    age=m["age"];used=list(m["used"])
    for l in range(n+1,end+1):
        age+=1
        if age>m["p"]["maxage"]:return dict(status="UNAVAILABLE",reason="Observed schedule outside scenario endurance")
        if l in stops:age=0;used.append(stops[l])
    if len(stops)>3 or not legal(used):return dict(status="UNAVAILABLE",reason="Historical schedule outside comparison envelope")
    return dict(status="ALIGNED",stops=stops)

def matched(field,driver,branch):
    aligned=observed_schedule(field,driver,branch)
    if aligned["status"]!="ALIGNED":return aligned
    stops=aligned["stops"];m=branch["model"];n=m["origin"];end=m["distance"]
    rows={x["lap_number"]:x for x in field.laps if x["driver_number"]==driver}
    out={}
    scenarios={"Origin conditions":environment(m),"Weather reversal + neutralisation stress":environment(m,True)}
    observed,note=released_environment(field,rows,m)
    if observed is not None:scenarios["Revealed race-control and rain schedule"]=observed
    for name,env in scenarios.items():
        w=draws(m)
        common=(m,branch["peers"],branch["interaction"],env)
        try:policy=rollout(*common,w=w)[0]
        except NoContinuation as exc:return dict(status="UNAVAILABLE",reason=name+" · "+str(exc))
        historical=rollout(*common,fixed=stops,w=w)[0]
        diff=policy-historical
        out[name]=dict(mean=float(diff[:,-1].mean()),mcse=float(diff[:,-1].std(ddof=1)/np.sqrt(len(diff))),quantiles=np.quantile(diff[:,-1],[.1,.5,.9]).tolist(),
            cumulative=np.quantile(diff,[.1,.5,.9],axis=0).T.tolist())
    return dict(status="PAIRED",scenarios=out,environment_note=note,actual_stops=stops,origin=n,distance=end,worlds=WORLDS)

