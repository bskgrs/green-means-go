"""v0.2 session coordinator. The post-race evaluator opens only after the final event."""
import numpy as np
from session import Session
from strategy import DEFAULT,estimate,alternatives,legal
from timing import CATALOG
from decisions import opponent_evidence,short_history_preview
from adaptive import COMPOUNDS,context,model,draws,plan,reference,candidates,schedule,fresh,traffic
from policy import freeze_branch,matched,observed_schedule,NoContinuation
from grid import compare
from classification import final_result
from intervention import evaluate,control_card
from pitcrew import bind, epoch, pit_worlds, statistics, EVENT

def unsupported(s):
    if s.get("lane")=="CLOSED":return "Released pit lane restriction. No stop plan issued."
    if s.get("session")=="2025-08-R" and (not s.get("trace_complete") or not s.get("stints") or "remaining" not in s):
        return "Monaco three-set requirement: complete stint evidence required; set identity remains a proxy."
    if s.get("session")=="2025-23-R" and s.get("age") is not None and s["age"]>=25:
        return "Qatar 25-lap limit: no further modeled lap on this set."
    if s["track"]!="GREEN":return "Green-flag model suspended · "+s["track"]
    if s["remaining"]<=0:return "Race distance complete."
    if s["on_pit_boundary"] or s["age"] is None or s["compound"] not in COMPOUNDS or s["rain"] is None:return "Pit boundary or missing current tyre/weather evidence."
    if len(s["history"])<5:return "Five consecutive comparable laps required."
    return ""

class AdaptiveSession(Session):
    def __init__(self,*args):
        super().__init__(*args);self.params["finish"]=True
        self.utc_zero=epoch(args[0].utc_origin) if args[0].utc_origin else None
        self.grid_origin=None
        self.params["maxage"]=25 if args[0].session=="2025-23-R" else 2**31-1  # Nonbinding sentinel, no physical tyre-life prior.
        self.params.update(service_mode="Team empirical",manual_service=2.5)
        self.trains={};self.deleted=set();self.history_bank={};self.contexts={};self.feed=[];self.branch=None;self.regime={};self.preview_origin=None;self.recent_peers=set();self.branch_attempted=False
    def push(self,t,source,note):self.feed.append((t,source,note))
    def consume(self,stamp,group):
        field=self.field;previous={d:r["compound"] for d,r in field.last.items()}
        changed=field.ingest(stamp,group)
        for kind,v in group:
            if kind=="race_control_messages":
                import re
                match=re.search(r"CAR\s+(\d+)\b.*?DELETED.*?\bLAP\s+(\d+)\b",v.get("Message") or "",re.I)
                if match:self.deleted.add((match[1],int(match[2])))
            if kind=="lap":
                r=v[0];d=r["driver_number"]
                if r["is_inlap"]:self.push(stamp,"Pit-in / L"+str(r["lap_number"]),r["driver_code"]+" entered pits")
                if d in previous and r["compound"]!=previous[d]:self.push(stamp,"Timing / L"+str(r["lap_number"]),r["driver_code"]+" changed to "+str(r["compound"]))
            if kind in ("track_status","weather_data"):
                value=v["Status"] if kind=="track_status" else v["Rainfall"]
                if self.regime.get(kind)!=value:self.push(stamp,kind,"Track "+field.track() if kind=="track_status" else "Rainfall "+str(value))
                self.regime[kind]=value
        origins={d:field.origin(d) for d in changed};self.contexts.update(origins)
        for d,o in origins.items():
            # Only the ahead gap at this crossing is visible. A missing gap
            # remains unknown, including a possible leader.
            if o['ahead'] is not None:
                self.trains[d,o['lap']]=o['ahead'][0]<=self.interaction['train']
            if len(o['history'])>=3:
                self.history_bank[d,o['stint'],o['history'][0][0]]=dict(
                    driver=d,compound=o['compound'],stamp=o['stamp'],stint=o['stint'],
                    rain=o['rain'],track=o['track'],history=o['history'])
        for d,s in origins.items():
            s["crew"]=bind(s,field.session,self.utc_zero)
            reason=unsupported(s);old=self.models.get(d,{})
            # A foreign estimate is never built from a later crossing.
            valid=[o for who,o in self.contexts.items() if who!=d and o["stamp"]<=stamp and
                   o["track"]=="GREEN" and o["history"] and stamp-o["stamp"]<=o["history"][-1][2]]
            ctx=context(s,valid)
            if not reason:
                from tyres import learn,weather
                ctx["rubber"]=learn(s,valid,self.history_bank.values(),deleted=self.deleted,trains=self.trains)
                ctx["surface"]=weather(field.feeds["weather_data"]["rows"],stamp)
            md=dict(origin=s["lap"],window=[],rows=[],state="INSUFFICIENT EVIDENCE",rain=s["rain"],reason=reason,
                    visits=len(s["visits"]),trend=None,level=None,pit=None,ctx=ctx,n=len(s["history"]))
            if not reason:
                m=model(s,ctx,self.params);w=draws(m)
                v=candidates(s,m,w,reference(m),[],self.interaction)
                if not v or field.session=='2025-08-R':
                    from planner import schedules
                    from strategy import summarize
                    routes=list(schedules(s,m,w,[],self.interaction))
                    v=None
                    if routes:
                        # Rival windows are marginal pace proxies, not managed recommendations.
                        from adaptive import tyre_path
                        pref=lambda a:np.r_[0.,np.cumsum(a.mean(0))]
                        first=pref(w['old'])
                        after={c:pref(tyre_path(w,c,s['remaining'])) for c in COMPOUNDS}
                        costs={}
                        best_routes={}
                        average_loss=float(w["loss"].mean())
                        for route in routes:
                            prev=0
                            cost=0.
                            curve=first
                            for k,c in route:
                                cost+=curve[k-prev]+average_loss
                                prev=k
                                curve=after[c]
                            k=route[0][0] if route else s['remaining']
                            total=cost+curve[s["remaining"]-prev]
                            if total<costs.get(k,np.inf):
                                costs[k]=total
                                best_routes[k]=[[s["lap"]+t,c] for t,c in route]
                        if all(best_routes.values()):
                            m['required_routes']=[best_routes[k] for k in sorted(costs,key=costs.get)]
                        ks=sorted(costs)
                        v=summarize(w['common'].sum(1)[:,None]+np.array([costs[k] for k in ks]),ks,s['remaining'],s['lap'],self.params['tolerance'])
                if v:md.update(window=v["window"],rows=v["rows"],state=v["state"],near=v["near"],trend=m["own"],level=m["level"],pit=np.quantile(w["loss"],[.1,.5,.9]).tolist(),model=m)
            md["last_supported"]=s["lap"] if md["rows"] else old.get("last_supported")
            md["last_supported_time"]=stamp if md["rows"] else old.get("last_supported_time")
            self.models[d]=md
            if d!=self.driver and md["window"]!=old.get("window",[]):
                self.push(stamp,f"{s['code']} / L{s['lap']}","Window "+str(md["window"] or "closed"))
        if self.driver not in origins:return
        s=origins[self.driver];filtered={d:m for d,m in self.models.items() if fresh(field,d,m,stamp)}
        peers=opponent_evidence(field,self.driver,filtered)
        for q in peers:
            other=filtered[q["driver"]]["model"]
            q.update(forecast=other,sd=other["sd"])
        for d in sorted(self.recent_peers-set(filtered)):
            self.push(stamp,"Freshness / L"+str(s["lap"]),field.roster[d][0]+" window expired or lost support")
        self.recent_peers=set(filtered)
        rec=self.build(s,self.models[self.driver]["ctx"],peers,self.params,self.interaction)
        rec["control"]=control_card(s,self.preview_origin)
        rec["previous"]=None if not self.record else [self.record["origin"]["lap"],self.record["recommendation"]]
        if rec["rows"]:
            self.models[self.driver].update(rows=rec["rows"],window=rec["window"],model=rec["model"])
            cars={}
            blocked={}
            for d,info in filtered.items():
                o=self.contexts[d]
                if (field.session=="2025-23-R" and o["stamp"]<stamp
                    and o["age"]+1>=25 and o["lap"]+1<s["distance"]):
                    blocked[d]="In-progress 25th lap · set change unconfirmed"
                    continue
                cars[d]=dict(code=o["code"],team=o["team"],stamp=o["stamp"],lap=o["lap"],stint=o["stint"],
                    window=rec["window"] if d==self.driver else info["window"],model=rec["model"] if d==self.driver else info["model"])
            if self.driver in cars:
                rec["grid"]=dict(session=field.session,hold=rec["pit_intel"]["limits"],cutoff=stamp,distance=s["distance"],driver=self.driver,cars=cars,
                    excluded={d:blocked.get(d,"No current supported pace and tyre model") for d in field.roster if d not in cars})
                if self.grid_origin is None and len(cars)>=2:self.grid_origin=rec["grid"]
            mode=rec["pit_summary"]["basis"]
            if not self.record or self.record.get("pit_summary",{}).get("basis")!=mode:
                self.push(stamp,f"Pit loss / L{s['lap']}",s["team"]+" · "+mode)
        if rec.get("exchange",{}).get("Undercut",0)>0 and peers and peers[0]["gap"]<0:
            self.push(stamp,"Paired entry scenario / L"+str(s["lap"]),"Possible undercut on "+peers[0]["code"])
        if rec["rows"] and not self.branch_attempted:
            self.branch_attempted=True
            m=rec["model"]
            try:self.branch=freeze_branch(m,peers,dict(self.interaction),s["stamp"])
            except NoContinuation as exc:
                rec["branch_unavailable"]=str(exc);self.push(stamp,"Simulation",str(exc))
            else:rec["adaptive_branch"]=self.branch
        rec.update(session=field.session,source_hashes=list(CATALOG[field.session][3:]),field_at_origin=field.tower())
        previous=self.record
        self.journal.append(rec);self.records.append(rec);self.record=rec
        if rec["rows"]:self.preview_origin=rec
        if not previous or (previous["recommendation"],previous["window"])!=(rec["recommendation"],rec["window"]):
            self.push(stamp,f"Decision / L{s['lap']}",rec["recommendation"]+" · "+str(rec["window"] or "no pit window"))
        if rec.get('strategy'):self.push(stamp,"Engineer",rec["reason"])
    def build(self,s,ctx,peers,p,interaction):
        p=dict(p);reason=unsupported(s)
        if s.get("session")=="2025-23-R":p["maxage"]=min(25,p["maxage"])
        r=dict(version="desktop/0.6",seed=71219,origin=s,assumptions=p,interaction=dict(interaction),context=ctx,peers=peers,rows=[],window=[],recommendation="INSUFFICIENT EVIDENCE",reason=reason,scenarios=[],fork=None)
        if reason:return r
        m=model(s,ctx,p)
        m["stint"]=s["stint"]
        m["managed_version"]="0.6"
        m["stamp"]=s["stamp"]
        w=draws(m)
        crew=m["crew"]
        r.update(model=m,diagnostics=dict(level=m["level"],trend=m["own"],shared=ctx["shared"],local=m["local"]))
        r["pit_summary"]=dict(basis=w["loss_basis"],total=np.quantile(w["loss"],[.1,.5,.9]).tolist(),
            stationary=np.quantile(w["service"],[.1,.5,.9]).tolist() if np.any(w["service"]) else None,
            circuit_pairs=len(crew["circuit_nonservice"]),total_pairs=len(crew["raw_total"]),
            pit_now_mean_delta=float(w["loss"].mean()-p["loss"]),worlds=len(w["loss"]))
        if peers:
            q=peers[0]
            r["threat"]=dict(code=q["code"],gap=q["gap"],relative=q["relative_pace"])
        from frontier import build
        from intervention import peer_paths
        paths=list(peer_paths(s,peers,len(w['loss'])))
        if paths and interaction['action']=='Cover next entry':
            q,path=paths[0]
            if s['lap']+1 in q['feasible_laps']:paths[0]=(q,path+draws(q['forecast'])['loss'][:,None])
        selected=build(r,w,paths)
        if not selected:
            r['reason']='No legal continuation within three stops, stock and mileage limits.'
            r.pop('diagnostics')
            r.pop('model')
            r.pop('pit_summary')
            return r
        r['strategy']=selected
        return r
    def preview(self,params,interaction,short=False,record=None):
        r=record or self.preview_origin or self.record
        if not r:return None
        s=r["origin"]
        if s.get("session")=="2025-23-R":params=dict(params,maxage=min(25,params["maxage"]))
        if short and unsupported(s).startswith("Five") and s["history"]:return short_history_preview(s,{k:params[k] for k in DEFAULT})
        return self.build(s,r["context"],r["peers"],params,interaction)
    def fork(self,k):
        r=self.record
        if not r or self.clock.complete or self.clock.now!=r["origin"]["stamp"]:raise ValueError("Step to a current crossing")
        x=next((x for x in r["rows"] if x["k"]==k),None)
        if x is None:raise ValueError("Choose a feasible plan")
        m=r["model"];n=m["origin"];c=r["diagnostics"]["newcompound"];w=draws(m)
        c=x['stops'][0][1] if x['stops'] else m['compound']
        from planner import price
        from intervention import peer_paths
        fees={}
        routes=[[(lap-n,c) for lap,c in x["stops"]]]
        peers=list(peer_paths(r["origin"],r["peers"],len(w["loss"])))
        price(r["origin"],m,w,peers,r["interaction"],routes,fees)
        paths=schedule(m,w,x["stops"],fees).cumsum(axis=1)
        fork=dict(origin_lap=n,origin_stamp=r["origin"]["stamp"],k=k,stops=x["stops"],stop=x["lap"],compound=c,quantiles=np.quantile(paths,[.1,.5,.9],axis=0).T.tolist(),mean=paths.mean(axis=0).tolist())
        self.journal.lock_fork(dict(origin=r["origin"],fork=fork,session=r["session"],policy="ANALYST_FIXED_PLAN"))
    def review(self,cancel=None):
        if not self.clock.complete:raise ValueError("Post-race gate closed")
        records=self.journal.records();b=next((r["adaptive_branch"] for r in records if "adaptive_branch" in r),None)
        rows=[x for x in self.field.laps if x["driver_number"]==self.driver]
        a=[dict(lap=x["lap_number"],stamp=x["lap_end_session_s"],compound=x["compound"],pit=x["is_inlap"]) for x in rows]
        aligned=bool(b and a and a[-1]["lap"]==b["model"]["distance"] and any(x["lap"]==b["origin_lap"] and x["stamp"]==b["origin_stamp"] for x in a))
        v=dict(official=final_result(self.field.session,self.driver),actual=a,observed_pits=[x["lap"] for x in a if x["pit"]],
            branch=b,observed_s=a[-1]["stamp"]-b["origin_stamp"] if aligned else None,matched=matched(self.field,self.driver,b),analyst=self.journal.read_fork(),
            control_intervals=self.field.feeds["track_status"]["rows"],origin_aligned=aligned)
        grid=next((r["grid"] for r in records if len(r.get("grid",{}).get("cars",{}))>=2),None)
        if grid:
            car=grid["cars"][self.driver]
            actions=observed_schedule(self.field,self.driver,dict(model=car["model"],origin_stamp=car["stamp"]))
            v["grid_origin_lap"]=car["lap"]
            v["grid_ex_ante"]=compare(grid,cancel=cancel)
            v["grid_matched"]=actions
            if actions["status"]=="ALIGNED":
                v["grid_matched"]={name:compare(grid,policy=policy,mode=mode,fixed=actions["stops"],cancel=cancel) for name,policy,mode in (
                    ("Team / independent","Independent pace","Team empirical"),("Fixed / independent","Independent pace","Fixed total"),
                    ("Team / cover","Cover undercut","Team empirical"))}
        self.journal.finish(v);return v

