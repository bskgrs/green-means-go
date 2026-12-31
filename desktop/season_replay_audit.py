"""Chronological desktop integration checks. One managed driver per race."""
import json,sys,tempfile,traceback,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from timing import BASE,Archive
from season import EVENTS,status,feed
from telemetry import Telemetry
from live import AdaptiveSession
from pitcrew import EVENT,population
from grid import compare
from policy import observed_schedule

def run(sid):
    row={"session":sid,"race":EVENTS[sid]["label"],"availability":status(sid,BASE),"replay":"FAILED"}
    try:
        a=Archive(sid);d="4" if "4" in a.roster else next(iter(a.roster));row["roster"]=len(a.roster)
        row["managed"]=d;row["rules"]={"2025-08-R":"3 sets (conservative eligibility)","2025-23-R":"25 laps/set including earlier mileage"}.get(sid,"Dry compound rule; inventory assumed")
        t=Telemetry(sid,BASE,a.utc_origin,a.start_clock);row["geometry_drivers"]=sum(len(series[0])>0 for series in t.feeds["pos"].values());del t
        with tempfile.TemporaryDirectory() as temp:
            s=AdaptiveSession(a,d,temp)
            try:
                clock=time.perf_counter()
                s.clock.advance(float("inf"),s.consume)
                row.update(replay="COMPLETE",crossing_drivers=len(s.field.last),committed=len(s.records),supported=sum(bool(r["rows"]) for r in s.records),
                       crew_prior=sum(map(len,population(EVENT[sid],a.roster[d][1]).values())),official=s.field.session and bool(feed(sid,"session_result")))
                from collections import Counter
                row.update(actions=dict(Counter(x['recommendation'] for x in s.records)),seconds=time.perf_counter()-clock,
                   flags=dict(Counter(flag for x in s.records for flag in x.get('strategy',{}).get('flags',[]))),
                   executions=[(e['lap'],e['executed']) for e in (s.branch or {}).get('events',[]) if e['executed']])
                g=s.grid_origin;row["first_grid"]=g["cars"][d]["lap"] if g else None
                review=s.review()
                row["single_plan"]=review["matched"]["status"]
                row["single_reason"]=review["matched"].get("reason")
                row["classification"]=review["official"]
                x=review.get("grid_ex_ante",{})
                if g:
                    from journal import encoded
                    row["replay_parity"]=encoded(compare(g))==encoded(x)
                    if not row["replay_parity"]:raise AssertionError("Live vs journal fork")
                row["grid_size"]=len(g["cars"]) if g else 0
                row["service_n"]=sum(r.get("stop_duration") is not None for r in feed(sid,"pit"))
                row["sample"]=(x.get("example") or {}).get("drivers",{})
                row["worlds"]={k:x.get(k) for k in ("limits","worlds","completed","paired","unsupported","excluded_worlds","reason","mcse","call","age_extrapolation_pairs","half_means","prob_faster","example_world","horizons")}
                row["worlds"]["example_world"]=(x.get("example") or {}).get("world")
                if g:
                    obs=review["grid_matched"]
                    if "Team / independent" in obs:
                        row["matched_by_policy"]={name:r["paired"] for name,r in obs.items()}
                        match=obs["Team / independent"]
                        car=g["cars"][d]
                        plan=observed_schedule(s.field,d,dict(model=car["model"],origin_stamp=car["stamp"]))
                        row["matched_parity"]=encoded(compare(g,fixed=plan["stops"]))==encoded(match)
                        if not row["matched_parity"]:raise AssertionError("Matched journal parity")
                        row["matched"]=match["status"];row["matched_pairs"]=match["paired"]
                        row["endpoint"]=match["endpoint"];row["full_distance"]=match["full_distance"]
                        row["full_summary"]=match["full_summary"];row["horizons"]=match["horizons"];row["mcse"]=match.get("mcse")
                        row["match_exclusions"]=match["excluded_worlds"]
                        row["order_delta"]=match["order_delta"]
                    else:row["matched"]=obs.get("reason",obs["status"])
                else:row["matched"]="No supported grid origin"
            finally:s.journal.con.close()
        row["missing"]=[k for k,v in EVENTS[sid]["feeds"].items() if not v]
    except Exception:row["error"]=traceback.format_exc()
    return row
if __name__=="__main__":
    dest=Path(sys.argv[1]);dest.mkdir(exist_ok=True)
    ids=sys.argv[2:] or list(EVENTS)
    with ProcessPoolExecutor(3) as pool:
        jobs={sid:pool.submit(run,sid) for sid in ids}
        for sid,f in jobs.items():
            row=f.result();(dest/(sid+".json")).write_text(json.dumps(row,indent=2),encoding="utf8");print(sid,row.get("error",row["replay"]),flush=True)
