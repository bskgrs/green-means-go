"""Asynchronous, origin-bound race scenarios. No archive or historical driver state is read here."""
import heapq
import math
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
from scipy.special import log_ndtr, ndtri_exp

from adaptive import reference
from pitcrew import pit_worlds
from strategy import legal

POLICIES=("Independent pace","Cover undercut","Overcut","Protect position","Avoid double stack","Delayed response","No response")
CONDITIONS=("Origin conditions","SC stress","VSC stress","Rain reversal stress","Drying track","Wetting track","Standing water","Emergency tyre change")

@dataclass
class Car:
    number:str
    lap:int
    stamp:float
    compound:str
    age:int
    stint:int
    used:frozenset
    stops:list=field(default_factory=list)
    crossings:dict=field(default_factory=dict)
    status:str="RUNNING"
    pace_shock:float=0.
    responded:tuple=()
    window:tuple=()
    beyond_exposure:bool=False
    route:list=None

def prepare(snapshot,worlds,service_mode,manual):
    if worlds not in (32,96,192,384):raise ValueError("Choose 32, 96, 192 or 384 worlds")
    cars={}
    distance=snapshot["distance"]
    weather=np.random.default_rng(65031).normal(0,.20,(worlds,distance+1))
    for number,origin in sorted(snapshot["cars"].items()):
        m=origin["model"]
        if origin["stamp"]>snapshot["cutoff"] or origin["lap"]!=m["origin"]:raise ValueError("Grid origin identity")
        if number==snapshot["driver"] and m.get("managed_version") and "command" not in m:raise ValueError("Missing managed action")
        params=dict(m["p"],service_mode=service_mode,manual_service=manual)
        factors=[pit_worlds(m["crew"],params,worlds,i) for i in range(3)]
        rng=np.random.default_rng([9193,int(number)])
        innovations=rng.normal(0,m["sd"],(worlds,distance+1))
        span=m["span"]
        damping=-span*np.expm1(-np.arange(distance+max(0,int(m["age"]))+3)/span)
        replacement=reference(m)
        supported=[c for c,v in m["offsets"].items() if v[2].startswith("released") and v[0]+v[1]<0 and legal(m["used"]+[c])]
        if supported:replacement=min(supported,key=lambda c:(m["offsets"][c][0],c))
        # Scenario: a same-compound replacement resets the measured local trend.
        # Bound the backward projection by this driver's observed history span.
        if replacement==m["compound"] and m.get("age_exposure") and m["shared_known"]:
            params["advantage"]=m["local"]*damping[min(int(m["age"]),int(span))]
            m=dict(m,p=params)
        curves=None
        if m.get("rubber") is not None:
            from tyres import template
            ages=np.arange(1,len(damping)+1)
            curves={c:template(m,c,ages) for c in m["offsets"]}
        cars[number]=dict(curves=curves,perturb=np.random.default_rng([753,int(number)]).uniform(-1,1,worlds),survival_u=np.random.default_rng([1943,int(number)]).random(worlds),origin=origin,m=m,factors=factors,noise=innovations,g=damping,median_loss=float(np.median(factors[0][0])),
            replacement=replacement,levels=rng.uniform(*m["level_band"],worlds),gain=rng.triangular(-1,0,1,worlds)+params["advantage"])
    return cars,weather

def response(policy,near,lead,lag,space,default):
    """lag counts own completed laps since a visible rival entry. Positive lead means ahead."""
    if policy=="Avoid double stack" and not space:return False
    if lag is None or not near:return default
    if policy=="Cover undercut":return True
    if policy=="Protect position" and lead>0:return True
    if policy=="Overcut":return lag>=2
    if policy=="Delayed response":return lag>=1
    return default

def race(snapshot,prepared,shared,world,policy,first,cache,retire=None,fixed=None,conditions="Origin conditions"):
    if policy not in POLICIES:raise ValueError("Unknown policy")
    if conditions not in CONDITIONS:raise ValueError("Unknown conditions scenario")
    own=snapshot["driver"];cut=snapshot["cutoff"];end=snapshot["distance"]
    origin_pace=prepared[own]["m"]["level"]
    def crossover(c):
        # Stress paths change only after a released simulated clock tick.
        if c.stamp-cut<2*origin_pace:return None
        if conditions=="Rain reversal stress":return "MEDIUM" if prepared[own]["m"]["rain"] else "INTERMEDIATE"
        return {"Drying track":"MEDIUM","Wetting track":"INTERMEDIATE","Standing water":"WET"}.get(conditions)
    def exposure(c):
        elapsed=c.stamp-cut
        if elapsed<2*origin_pace:return 1.,0.
        target=crossover(c)
        if target:
            from intervention import surface_penalty
            return 1.,surface_penalty(c.compound,target)
        if elapsed<4*origin_pace:
            if conditions=="SC stress":return .55,25.
            if conditions=="VSC stress":return .75,15.
        return 1.,0.
    cars={};queue=[];boxes={};entries={};history=[];flag=False;invalid=None
    for d,p in prepared.items():
        o=p["origin"];m=p["m"];n=o["lap"]
        cars[d]=Car(d,n,o["stamp"],m["compound"],m["age"],o["stint"],frozenset(m["used"]),crossings={n:o["stamp"]})
    def pace(d,c):
        p=prepared[d];m=p["m"];k=c.lap+1-m["origin"];g=p["g"]
        slope=m["local"] if m.get("age_exposure") and c.compound==m["compound"] else .1
        local=m["local"]*g[k] if not c.stops else -p["gain"][world]+m["offsets"][c.compound][0]+slope*g[c.age]
        if p["curves"] is not None:
            curve,spread=p["curves"][c.compound]
            local=curve[int(c.age)]+spread[int(c.age)]*p["perturb"][world]
        return p["levels"][world]+m["shared"]*g[k]+local+.6*c.pace_shock+p["noise"][world,c.lap+1]+shared[world,c.lap+1]

    def decision(d,c):
        p=prepared[d];m=p["m"];R=end-c.lap;new=p["replacement"];age=c.age
        changed_weather=crossover(c)
        if changed_weather:
            new=changed_weather
            if new=="MEDIUM" and not legal(c.used|{new}):new="HARD"
        cap=m["p"]["maxage"];budget=len(c.stops)<3 and m["p"]["inventory"]
        may_pit=budget and age+1<=cap and R>1
        if d==own and "command" in m:
            from execution import route,next_plan,command_at
            if fixed is not None:
                new=fixed.get(c.lap+1)
                return (None,None) if new and R<=1 else (bool(new),new or c.compound)
            arm="Pit now" if conditions=="Emergency tyre change" and first=="Adaptive" else first
            if c.lap==m["origin"]:c.route=route(m,arm)
            if c.route is None:return None,None
            move=float(np.mean(p["factors"][0][0]-p["factors"][0][1]))
            queue_wait=max(0.,boxes.get(p["origin"]["team"],0)-c.stamp-m["level"]-move)
            c.route=next_plan(m,c.route,c.lap,len(c.stops),arm,c.pace_shock,changed_weather,exposure(c)[0],move,queue_wait)
            if c.route is None:return None,None
            new=command_at(c.route,c.lap)
            c.window=tuple(t for t,_ in c.route if t>c.lap)
            return (bool(new),new or c.compound)
        # Opponents whose rules require multiple changes use a feasible
        # origin schedule. A missed in-progress lap cannot be backdated.
        if d!=own and m.get("required_routes"):
            if c.route is None:
                c.route=next((stops for stops in m['required_routes'] if stops and stops[0][0]>c.lap),None)
            if c.route is None:return None,None
            new=dict(c.route).get(c.lap+1)
            return bool(new),new or c.compound
        def cost_options():
            g=p["g"];k=np.arange(1,R+1);off=c.lap-m["origin"]
            old_slope=m["local"] if m.get("age_exposure") and c.compound==m["compound"] else .1
            new_slope=m["local"] if m.get("age_exposure") and new==m["compound"] else .1
            old=m["local"]*g[off+k] if not c.stops else -m["p"]["advantage"]+m["offsets"][c.compound][0]+old_slope*g[age+k-1]
            if p["curves"] is not None:old=p["curves"][c.compound][0][int(age):int(age)+R]
            pre=np.cumsum(old+exposure(c)[1] if changed_weather else old);times=np.full(R,np.inf)
            if legal(c.used) and age+R<=cap:times[-1]=pre[-1]
            if budget and legal(c.used|{new}):
                ks=k[:-1];valid=(age+ks<=cap)&(R-ks<=cap)
                post=np.r_[0.,np.cumsum(-m["p"]["advantage"]+m["offsets"][new][0]+new_slope*g[:R])]
                if p["curves"] is not None:post=np.r_[0.,np.cumsum(p["curves"][new][0][:R])]
                factor,_=exposure(c)
                burden=p["median_loss"]
                if factor!=1.:
                    total,service,_=p["factors"][min(1,len(c.stops))]
                    burden=float(np.median((total-service)*factor+service))
                times[:-1]=np.where(valid,pre[:-1]+burden+post[R-ks],np.inf)
            if p['curves'] is not None and R>1 and not np.isfinite(times[-1]) and budget:
                from tyres import duration_stress,regret
                loss=duration_stress(m,c.compound,age,k)+duration_stress(m,new,0,R-k)
                times=regret(times,loss)
            return times
        # Reuse deterministic within-stint costs. Origin innovations are allowed to decay along the old set.
        key=(d,c.lap,age,c.compound,c.used,len(c.stops),exposure(c)[0],changed_weather)
        if key not in cache:cache[key]=cost_options()
        costs=cache[key]+c.pace_shock*1.5*(1.-.6**np.arange(1,R+1))
        if not np.isfinite(costs).any():return None,None
        # An occupied shared garage changes the immediate option. A later
        # planned entry is not a reservation and other teams cannot block it.
        if snapshot.get("session") and may_pit:
            release=boxes.get(p["origin"]["team"])
            if release is not None:
                expected_arrival=c.stamp+m["level"]+p["median_loss"]-float(np.median(p["factors"][0][1]))
                costs[0]+=max(0.,release-expected_arrival)
        # Use last jointly completed crossings. Missing cars cannot supply empty track evidence.
        if p["curves"] is not None and may_pit and np.isfinite(costs[0]):
            gaps=[]
            for q in cars.values():
                if q is c or q.status!="RUNNING":continue
                j=min(q.lap,c.lap)
                if j in q.crossings and j in c.crossings:
                    gaps.append(q.crossings[j]-c.crossings[j]+2*(prepared[q.number]["m"]["level"]-m["level"])-p["median_loss"])
            if any(-2<=v<0 for v in gaps):costs[0]+=1.
        k=int(np.argmin(costs));c.window=tuple((c.lap+int(i)+1) for i in np.where(costs<=costs[k]+m["p"]["tolerance"])[0] if i<R-1)
        now=bool(may_pit and costs[0]+m["p"]["tolerance"]<min(costs[1:],default=np.inf))
        if p['curves'] is not None and may_pit and not np.isfinite(costs[-1]):
            # An obligatory stop cannot be deferred indefinitely on near ties.
            now=bool(np.isfinite(costs[0]) and costs[0]<min(costs[1:],default=np.inf))
        if d==own and fixed is not None:
            action=fixed.get(c.lap+1)
            if action and not may_pit:return None,None
            return bool(action),action or new
        if d==own and c.lap==m["origin"]:
            if conditions=="Emergency tyre change" and first=="Adaptive":return (True,new) if may_pit else (None,None)
            if first=="Pit now":return (True,new) if may_pit else (None,None)
            if first=="Wait one":return (False,new) if np.isfinite(costs[1:]).any() else (None,None)
        # A cover scenario reacts to the managed rival, without recursively
        # interpreting unrelated third-party stops as fresh undercut attempts.
        others=[(when,who,lap) for who,(when,lap) in entries.items() if who==own and who!=d and when<=c.stamp]
        if d!=own and others and may_pit:
            # Only opponents change response policy. The managed policy stays fixed across scenarios.
            when,rival,lap=max(others)
            peer=cars[rival];both=c.crossings.keys() & peer.crossings.keys()
            if both and c.responded!=(rival,lap):
                common=max(both);lead=peer.crossings[common]-c.crossings[common]
                near=abs(lead)<=p["median_loss"] and c.stamp-when<=2*m["level"]
                now=response(policy,near,lead,max(0,c.lap-lap),boxes.get(p["origin"]["team"],0)<=c.stamp,now)
                if near and now:c.responded=(rival,lap)
        if policy=="Avoid double stack" and d!=own and boxes.get(p["origin"]["team"],0)>c.stamp:
            now=False
        if policy=="No response" and d!=own:
            now=(c.lap+1==next(iter(p["origin"]["window"]),[None])[0])
        # An immediate mandatory stop wins over a deferrable response.
        if R>1 and np.isfinite(costs[0]) and not np.isfinite(costs[1:]).any():now=True
        if snapshot.get("session")=="2025-08-R" and not changed_weather and exposure(c)[0]==1. and legal(c.used) and c.age+R<=cap:
            now=False
        return now and may_pit,new

    def schedule_next(d,partial=False):
        nonlocal invalid
        c=cars[d];p=prepared[d];m=p["m"]
        if partial:stop,new=False,c.compound
        else:stop,new=decision(d,c)
        if stop is None:
            invalid="Infeasible continuation";c.status="UNSUPPORTED";return
        if c.age+1>m["p"]["maxage"]:
            invalid="Set mileage exhausted";c.status="UNSUPPORTED";return
        factor,delay=exposure(c)
        dt=pace(d,c)+delay
        if partial:
            elapsed=cut-c.stamp
            sigma=m["sd"]
            if sigma>0:
                # Condition the local pace innovation on survival to the fork, within
                # this driver's parameter and shared-condition scenario. No next lap is read.
                mu=dt-p["noise"][world,c.lap+1]
                log_survival=log_ndtr((mu-elapsed)/sigma)
                dt=mu-sigma*ndtri_exp(log_survival+np.log1p(-p["survival_u"][world]))
                c.pace_shock=(dt-mu-p["noise"][world,c.lap+1])/.6
            if c.stamp+dt<=cut:
                invalid="No supported residual time after fork";c.status="UNSUPPORTED";return
        if dt<=0:raise ValueError("Nonpositive simulated lap")
        ordinal=len(c.stops)
        if stop:
            total,service,_=p["factors"][ordinal]
            dt+=(total[world]-service[world])*factor
            # Combined loss already embeds transition work. No second warm-up charge.
            # Add only incremental rejoin stress after the next common crossing.
        elif not partial:
            if p["curves"] is not None:
                # A common crossing can constrain gains even when a pass is not observed.
                for other in cars.values():
                    if other is c or other.status!="RUNNING" or other.lap!=c.lap:continue
                    gap=c.stamp-other.stamp
                    if 0<gap<=2 and not (other.stops and other.stops[-1][0]==c.lap):
                        dt=max(dt,follow(dt,prepared[other.number]["m"]["level"],gap,snapshot.get("session")))
            # One-lap following scenario: a recently rejoined opponent crossed this line
            # at most two seconds ahead. An assumed one-second delay changes elapsed time.
            for other in cars.values():
                previous=other.crossings.get(c.lap)
                if (other is not c and other.status=="RUNNING" and previous is not None
                    and 0<c.stamp-previous<=2 and other.stops and other.stops[-1][0]==c.lap):
                    dt+=1.
                    break
        heapq.heappush(queue,(c.stamp+dt,0 if stop else 1,d,new))
    for d,c in cars.items():schedule_next(d,partial=c.stamp<cut)
    while queue:
        t,event,d,new=heapq.heappop(queue);c=cars[d];p=prepared[d];n=c.lap+1
        if event==0:
            team=p["origin"]["team"];duration=p["factors"][len(c.stops)][1][world]
            service_start=max(t,boxes.get(team,t));boxes[team]=service_start+duration
            entries[d]=(t,n);c.stops.append((n,new,float(t),float(boxes[team])))
            heapq.heappush(queue,(boxes[team],1,d,new));continue
        c.lap=n;c.crossings[n]=t;c.stamp=t
        c.pace_shock=.6*c.pace_shock+p["noise"][world,n]
        if c.stops and c.stops[-1][0]==n:
            c.age=0;c.compound=new;c.stint+=1;c.used=c.used|{new}
        else:c.age+=1
        exposure_limit=p["m"].get("age_exposure",{}).get(c.compound)
        if p["m"].get("age_exposure") and (exposure_limit is None or c.age>exposure_limit):c.beyond_exposure=True
        if retire and retire.get(d)==n:c.status="SCENARIO RETIREMENT"
        elif n==end or flag:
            flag=True;c.status="CHEQUERED IN SUBFIELD"
        history.append((round(float(t),4),d,n,c.compound,c.age,c.stint,c.status))
        if c.status=="RUNNING":schedule_next(d)
    target=cars[own]
    return target,cars,history,invalid

def follow(free,leader,gap,session):
    if not 0<gap<=2:return free
    # Monaco queues to the pace proxy. Elsewhere restrict the closing gain for
    # one crossing only. No order is forced if the leader stops or loses time.
    return max(free,leader if session=="2025-08-R" else leader-gap)

def compare(snapshot,policy="Independent pace",worlds=32,mode="Team empirical",manual=2.5,cancel=None,fixed=None,challenger="Adaptive",conditions="Origin conditions",converge=False):
    if not snapshot or snapshot["driver"] not in snapshot["cars"] or len(snapshot["cars"])<2:
        return dict(status="UNAVAILABLE",reason="Two or more fresh supported drivers required",worlds=worlds,completed=0,paired=0,unsupported=worlds,mcse=None)
    prepared,shared=prepare(snapshot,worlds,mode,manual)
    completed=0;extrapolated=0
    cache={};diff=[];times=[];missing={};example=None;relative={}
    margin=snapshot["cars"][snapshot["driver"]]["model"]["p"]["tolerance"]
    reference_arm="Wait one" if challenger in ("Adaptive","Pit now") or fixed is not None else "Adaptive"
    if challenger=="Wait one" and "command" not in prepared[snapshot["driver"]]["m"]:reference_arm="Wait one"
    distinct=[]
    identical=0
    paired_clocks=[];full=0;horizons={};orders=[]
    for i in range(worlds):
        if cancel is not None and cancel.is_set():return dict(status="CANCELLED",processed=i,worlds=worlds,completed=completed,paired=len(diff),unsupported=i-len(diff),mcse=None)
        a,cars,events,err=race(snapshot,prepared,shared,i,policy,challenger,cache,conditions=conditions)
        b,refs,_,err2=race(snapshot,prepared,shared,i,policy,reference_arm,cache,fixed=fixed,conditions=conditions)
        completed+=int(not err and not err2)
        key=f"L{a.lap}/L{b.lap}"
        horizons[key]=horizons.get(key,0)+1
        if fixed is not None and not err and not err2:
            full+=int(a.lap==b.lap==snapshot["distance"])
            paired_clocks.append((a,b,cars,refs,events,i))
            continue
        valid=not err and not err2 and a.lap==b.lap
        if example is None and valid:
            example=dict(world=i+1,events=events,drivers={d:dict(lap=c.lap,elapsed=c.stamp-snapshot["cutoff"],compound=c.compound,age=c.age,stint=c.stint,
                stops=c.stops,status=c.status,age_extrapolated=c.beyond_exposure,window=c.window,common_crossing_gap_s=(c.crossings[max(common)]-a.crossings[max(common)]) if (common:=c.crossings.keys() & a.crossings.keys()) else None) for d,c in cars.items()})
        if err or err2 or a.lap!=b.lap or (fixed is not None and a.lap!=snapshot["distance"]):
            reason=err or err2 or "Unequal or incomplete matched horizon";missing[reason]=missing.get(reason,0)+1;continue
        if [(t,c) for t,c,*_ in a.stops]==[(t,c) for t,c,*_ in b.stops]:identical+=1
        else:distinct.append(a.stamp-b.stamp)
        common=[d for d,peer in cars.items() if d!=snapshot["driver"] and a.lap in peer.crossings and b.lap in refs[d].crossings]
        if common and len(common)==len(cars)-1:
            orders.append(sum(cars[d].crossings[a.lap]<a.stamp for d in common)-sum(refs[d].crossings[b.lap]<b.stamp for d in common))
        times.append(a.stamp-snapshot["cutoff"]);diff.append(a.stamp-b.stamp)
        extrapolated+=int(a.beyond_exposure or b.beyond_exposure)
        for d,peer in cars.items():
            if d!=snapshot["driver"] and peer.lap==refs[d].lap==a.lap:
                relative.setdefault(d,[]).append((a.stamp-peer.stamp)-(b.stamp-refs[d].stamp))
        if converge and i+1 in (96,192) and len(diff)==i+1:
            left,right=np.array_split(diff,2)
            if 1.96*np.std(diff,ddof=1)/math.sqrt(len(diff))<=margin and abs(left.mean()-right.mean())<=margin:break
    attempted=i+1
    # Never advance past the subfield flag. Keep one common measured horizon
    # across all completed pairs. Preserve full-distance support separately.
    endpoint=None
    if paired_clocks:
        endpoint=min(min(a.lap,b.lap) for a,b,*_ in paired_clocks)
        if fixed and endpoint<=max(fixed):
            missing["Common horizon misses historical out-lap"]=len(paired_clocks)
        else:
            for a,b,cars,refs,events,idx in paired_clocks:
                if endpoint not in a.crossings or endpoint not in b.crossings:
                    raise ValueError("Missing common crossing")
                if any(n>=endpoint for n,*_ in a.stops):
                    missing["Adaptive out-lap outside shared horizon"]=missing.get("Adaptive out-lap outside shared horizon",0)+1
                    continue
                da=[];db=[]
                for d,peer in cars.items():
                    if d==snapshot["driver"] or endpoint not in peer.crossings or endpoint not in refs[d].crossings:continue
                    ga=a.crossings[endpoint]-peer.crossings[endpoint]
                    gb=b.crossings[endpoint]-refs[d].crossings[endpoint]
                    relative.setdefault(d,[]).append(ga-gb)
                    da.append(ga>0);db.append(gb>0)
                if da and len(da)==len(cars)-1:orders.append(sum(da)-sum(db))
                times.append(a.crossings[endpoint]-snapshot["cutoff"])
                diff.append(a.crossings[endpoint]-b.crossings[endpoint])
                extrapolated+=int(a.beyond_exposure or b.beyond_exposure)
                if example is None:
                    example=dict(world=idx+1,events=events,drivers={d:dict(lap=c.lap,elapsed=c.stamp-snapshot["cutoff"],compound=c.compound,age=c.age,stint=c.stint,
                        stops=c.stops,status=c.status,age_extrapolated=c.beyond_exposure,window=c.window,common_crossing_gap_s=(c.crossings[max(common)]-a.crossings[max(common)]) if (common:=c.crossings.keys() & a.crossings.keys()) else None) for d,c in cars.items()})
    summary=dict(status="PAIRED" if diff else "UNAVAILABLE",endpoint=endpoint,horizons=horizons,full_distance=full if fixed is not None else None,worlds=worlds,attempted=attempted,completed=completed,unsupported=attempted-len(diff),paired=len(diff),excluded_worlds=missing,
        cutoff=snapshot["cutoff"],supported=len(prepared),excluded=snapshot["excluded"],policy=policy,mode=mode,
        reference="Observed schedule" if fixed is not None else reference_arm,example=example,classification="UNAVAILABLE",
        conditions=conditions,relative_gap={d:dict(n=len(vals),mean=float(np.mean(vals))) for d,vals in relative.items()})
    summary["challenger"]=challenger
    summary["distinct_mean"]=float(np.mean(distinct)) if distinct else None
    summary["expected_time"]=float(np.mean(times)) if times else None
    summary["identical_paths"]=identical if fixed is None else None
    summary["distinct_paths"]=len(diff)-identical if fixed is None else None
    summary['order_delta']=dict(n=len(orders),mean=float(np.mean(orders)) if orders else None)
    if fixed is not None:
        finish=np.array([a.stamp-b.stamp for a,b,*_ in paired_clocks if a.lap==b.lap==snapshot["distance"]])
        summary["full_summary"]=dict(n=full,endpoint=snapshot["distance"],excluded=attempted-full,
            mean=float(finish.mean()) if full else None,mcse=float(finish.std(ddof=1)/math.sqrt(full)) if full>1 else None,
            faster=float((finish<0).mean()) if full else None,
            halves=[float(x.mean()) for x in np.array_split(finish,2)] if full>1 else None)
    if diff:
        a=np.asarray(diff);summary.update(mean=float(a.mean()),quantiles=np.quantile(a,[.1,.5,.9]).tolist(),mcse=float(a.std(ddof=1)/math.sqrt(len(a))) if len(a)>1 else None,
            time_band=np.quantile(times,[.1,.5,.9]).tolist(),prob_faster=float(np.mean(a<0)),half_means=[float(z.mean()) if len(z) else None for z in np.array_split(a,2)])
        margin=snapshot["cars"][snapshot["driver"]]["model"]["p"]["tolerance"]
        # At least two independent halves; full requested support for a directional call.
        half=summary["half_means"];se=summary["mcse"]
        precise=(len(a)==attempted and se is not None and 1.96*se<=margin and abs(half[0]-half[1])<=margin)
        summary["age_extrapolation_pairs"]=extrapolated
        directional=identical<len(diff) and precise and (fixed is None or full==attempted) and extrapolated==0 and not snapshot["excluded"] and not snapshot.get("hold") and abs(a.mean())>margin+1.96*se
        summary["limits"]=list(dict.fromkeys(list(snapshot.get('hold') or [])+
            (["identical action paths"] if identical==len(diff) else [])+(["identical elapsed paths"] if not np.any(a) else [])+
            (["practical margin"] if abs(a.mean())<=margin else [])+
            (["incomplete paired support"] if len(a)<attempted else [])+
            (["Monte Carlo spread"] if se is None or 1.96*se>margin else [])+
            (["age extrapolation"] if extrapolated else [])+(["missing rivals"] if snapshot["excluded"] else [])))
        summary["call"]=("CHALLENGER FAVORED" if a.mean()<0 else "REFERENCE FAVORED") if directional else "INDETERMINATE"
    return summary
