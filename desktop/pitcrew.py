"""Offline, hash-verified service observations and circuit loss accounting."""
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT=Path(__file__).resolve().parent/"pit_sources"
MANIFEST="2a864a88eec303dcdb8cca0a3e9f25256925c4221372b99c2862ceb07d9d3a5c"
from season import EVENTS,feed
EVENT={sid:{"2025-01-R":"mel","2025-02-R":"sha","2025-03-R":"suz"}.get(sid,sid) for sid in EVENTS}
# Do not transfer former AlphaTauri or Alfa Romeo observations to a different named crew.
ALIASES={"Red Bull":"Red Bull Racing","Haas":"Haas F1 Team"}
PUBLISHED="2024-03-03T00:00:00+00:00"  # publication of 2018–23 archive; no 2024 observations
SLOW=5.0  # descriptive service threshold, unrelated to errors or strategy optimization

def epoch(text):
    return datetime.fromisoformat(text.replace("Z","+00:00")).timestamp()

def unique(rows):
    index={}
    for key,value in rows:
        if key in index and index[key]!=value:raise ValueError(f"Conflicting stop {key}")
        index[key]=value
    return index

@lru_cache(maxsize=1)
def sources():
    manifest=(ROOT/"manifest.json").read_bytes()
    if hashlib.sha256(manifest).hexdigest()!=MANIFEST:raise ValueError("Pit source manifest identity")
    for name,entry in json.loads(manifest).items():
        if Path(name).name!=name or hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=entry["sha256"]:
            raise ValueError("Pit source hash mismatch: "+name)
    inputs=[]
    with (ROOT/"dhl-2023.csv").open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            if r["Season"]!="2023":raise ValueError("Unexpected season")
            if r["id.1"]=="0" and r["team"]=="0":continue
            service=float(r["duration"])
            if service<=0 or not np.isfinite(service):raise ValueError("Invalid stationary duration")
            inputs.append(((r["abbr"],r["driverNr"],int(r["lap"])),(ALIASES.get(r["team"],r["team"]),r["abbr"],service,epoch(PUBLISHED))))
    historical=list(unique(inputs).values())
    stops={};races={}
    for code in ("mel","sha","suz"):
        def read(part):return json.loads((ROOT/f"{code}-{part}.json").read_bytes())
        session,=read("session")
        if session["year"]!=2025:raise ValueError("Unexpected season")
        key=session["session_key"]
        drivers={r["driver_number"]:r["team_name"] for r in read("drivers") if r["session_key"]==key}
        end=epoch(session["date_end"]);races[code]=epoch(session["date_start"])
        pairs=[]
        for r in read("pit"):
            if r["session_key"]!=key or r["driver_number"] not in drivers:raise ValueError("Pit identity")
            if r["stop_duration"] is None:continue
            service=float(r["stop_duration"]);lane=r["lane_duration"]
            if not np.isfinite(service) or service<=0 or (lane is not None and service>lane):raise ValueError("Invalid stop time")
            d=r["driver_number"];stamp=epoch(r["date"])
            pairs.append(((str(d),r["lap_number"]),(drivers[d],service,stamp,lane)))
        stops[code]=unique(pairs)
        avail=max([end]+[r[2] for r in stops[code].values()])+86400
        historical.extend((team,code,service,avail) for team,service,_,_ in stops[code].values())
    for sid,e in EVENTS.items():
        code=EVENT[sid]
        if code in races:continue
        races[code]=epoch(e["start"])
        drivers={str(r["driver_number"]):r["team_name"] for r in feed(sid,"drivers")}
        rows=[]
        for r in feed(sid,"pit"):
            service=r.get("stop_duration");d=str(r["driver_number"]);lane=r.get("lane_duration")
            if service is None or d not in drivers:continue
            if service<=0 or not np.isfinite(service) or (lane is not None and lane<service):raise ValueError("Pit measurement")
            rows.append(((d,r["lap_number"]),(drivers[d],service,epoch(r["date"]),lane)))
        stops[code]=unique(rows)
        available=max([epoch(e["end"])]+[r[2] for r in stops[code].values()])+86400
        historical.extend((team,code,service,available) for team,service,_,_ in stops[code].values())
    return historical,stops,races

@lru_cache(maxsize=48)
def population(code,team):
    historical,_,races=sources()
    groups=defaultdict(list)
    for t,event,x,avail in historical:
        if t==team and event!=code and avail<races[code]:groups[event].append(x)
    return dict(groups)

@lru_cache(maxsize=1)
def archive_flags():
    """Descriptive labels only. Unflagged events are not certified routine."""
    sources()
    counts=defaultdict(lambda:[0,0])
    with (ROOT/"dhl-2023.csv").open(encoding="utf-8-sig",newline="") as stream:
        for r in csv.DictReader(stream):
            if r["id.1"]=="0" and r["team"]=="0":continue
            team=ALIASES.get(r["team"],r["team"])
            counts[team][0]+=int(r["irregular"]=="TRUE")
            counts[team][1]+=1
    return {team:tuple(ns) for team,ns in counts.items()}

@lru_cache(maxsize=48)
def statistics(code,team):
    groups=population(code,team)
    if not groups:return None
    a=np.array([x for row in groups.values() for x in row])
    q=np.quantile(a,[.1,.25,.5,.75,.9])
    # Resample complete event blocks for the stop-weighted mean.
    totals=np.array([sum(xs) for xs in groups.values()]);sizes=np.array([len(xs) for xs in groups.values()])
    boot=None
    if len(groups)>=3:
        blocks=np.random.default_rng(731).integers(len(groups),size=(500,len(groups)))
        boot=np.quantile(totals[blocks].sum(axis=1)/sizes[blocks].sum(axis=1),[.1,.9]).tolist()
    return dict(n=len(a),events=len(groups),mean=float(a.mean()),sd=float(a.std(ddof=1)) if len(a)>1 else None,
        median=float(q[2]),iqr=float(q[3]-q[1]),p10=float(q[0]),p90=float(q[4]),fastest=float(a.min()),maximum=float(a.max()),
        slow_fraction=float(np.mean(a>SLOW)),mean_block_band=boot,event_means={k:float(np.mean(x)) for k,x in groups.items()})

def bind(s,session,utc_zero):
    code=EVENT[session];_,stops,_=sources()
    matched=[]
    for pair in s["pit_samples"]:
        x=stops[code].get((pair["driver"],pair["lap"]))
        if x is None or utc_zero is None:continue
        _,service,stamp,lane=x
        # OpenF1's event must lie inside the confirmed lane passage (1 s source precision allowance).
        if lane is None or abs(lane-pair["lane"])>1 or not pair["pit_in"]-1<=stamp-utc_zero<=pair["pit_out"]+1:continue
        if stamp>=utc_zero+s["stamp"] or pair["pit_out"]>s["stamp"]:continue
        matched.append(pair["total"]-service)
    return dict(code=code,team=s["team"],driver=s["driver"],cutoff=s["stamp"],groups=population(code,s["team"]),
                circuit_nonservice=matched,manifest=MANIFEST,raw_total=[x["total"] for x in s["pit_samples"]])

def pit_worlds(binding,p,n,ordinal=0):
    """Stationary and net non-service components. Streams are independent across drivers and visits."""
    seq=np.random.SeedSequence([71219,int(binding["driver"]),ordinal,319])
    transit,crew,blocks=[np.random.default_rng(x) for x in seq.spawn(3)]
    groups=binding["groups"];rem=binding["circuit_nonservice"];raw=binding["raw_total"]
    mode=p.get("service_mode","Team empirical")
    typical=p["loss"];manual=p.get("manual_service",2.5)
    if mode not in ("Fixed total","Team empirical","Manual service"):raise ValueError("Unknown pit cost basis")
    if mode=="Fixed total":return np.full(n,typical),np.zeros(n),"Fixed user-specified total loss"
    total_only=mode!="Manual service" and (len(raw)>=3 and len(rem)<3 or not groups)
    if total_only:
        if len(raw)>=3 and mode!="Fixed total":
            total=transit.choice(raw,n);label="Released circuit total, service embedded"
        else:
            total=typical*transit.triangular(.75,1,1.25,n);label="Scenario total, service embedded"
        return total,np.zeros(n),label
    if mode=="Manual service":
        if not np.isfinite(manual) or manual<=0:raise ValueError("Invalid manual service")
        service=np.full(n,manual)
    else:
        # Journal serialization sorts object keys. Seeded draws must use identical
        # event indices both at the live fork and after reading the journal.
        events=[groups[key] for key in sorted(groups)]
        sizes=np.array([len(v) for v in events])
        # Bayesian event-block weights model uncertainty in event mix; conditional draws retain slow stops.
        weights=blocks.exponential(size=(n,len(events)))*sizes
        choose=(np.cumsum(weights,axis=1)<crew.random(n)[:,None]*weights.sum(axis=1)[:,None]).sum(axis=1)
        pick=crew.random(n)
        service=np.array([events[i][int(u*len(events[i]))] for i,u in zip(choose,pick)])
    if len(rem)>=3:nonservice=transit.choice(rem,n);label="Circuit excess minus its matched stationary service"
    else:nonservice=typical*transit.triangular(.75,1,1.25,n)-2.5;label="Scenario total adjusted around 2.50 s reference service"
    return nonservice+service,service,label
