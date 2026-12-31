"""Only Archive owns unreleased events. The model is called with released snapshots."""
import hashlib
import itertools
import json
from collections import defaultdict
from pathlib import Path
from replay import Race, TRACK, latest

BASE=Path(__file__).resolve().parent.parent
if not (BASE/"outputs/runs").is_dir():
    BASE=Path("C:/Projects/green-means-go")
from season import EVENTS,source_dir,feed
CATALOG={sid:(e["label"],e["distance"],e["rel"],e["source"]["completed_laps.json"],e["source"]["source_snapshot.json"]) for sid,e in EVENTS.items()}
LAP_FIELDS="driver_number driver_code team lap_number lap_start_session_s lap_end_session_s lap_time_s tyre_life_laps stint_number compound pit_in_session_s pit_out_session_s is_inlap is_outlap is_race_start_lap is_restart_lap track_status_raw source_row_index".split()
FEEDS={"track_status":["Status"],"weather_data":["Rainfall","TrackTemp","AirTemp","Humidity"],"race_control_messages":["Message"],"session_status":["Status"]}

def bound(path,expected):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError("Source integrity failure: "+str(path))
    return json.loads(raw)

class Archive:
    def __init__(self,session,root=None):
        _,self.distance,rel,lh,sh=CATALOG[session]
        data=source_dir(session,root or BASE)
        laps=bound(data/"completed_laps.json",lh)
        src=bound(data/"source_snapshot.json",sh)
        if src["metadata"]["session_id"]!=session:raise ValueError("Session mismatch")
        self.session=session
        self.utc_origin=src["metadata"]["source_time_origin_utc"]
        self.roster={r["DriverNumber"]:(r["Driver"] or r["DriverNumber"],r["Team"] or "Unknown") for r in src["laps"]["rows"] if r["DriverNumber"]}
        from season import feed as race_feed
        for entry in race_feed(session,"drivers"):
            d=str(entry["driver_number"])
            self.roster.setdefault(d,(entry.get("name_acronym") or d,entry.get("team_name") or "Unknown"))
        events=[]
        self.start_clock=None
        if session=="2025-09-R":
            from season import supplement
            from datetime import datetime
            starts=[r["Time"] for r in src["session_status"]["rows"] if r["Status"]=="Started"]
            if len(starts)!=1:raise ValueError("Ambiguous race start")
            self.start_clock=starts[0]
            control=json.loads(supplement("race_control.json").read_bytes())
            marker,=[r for r in control if r["category"]=="SessionStatus" and r["message"]=="SESSION STARTED"]
            start=datetime.fromisoformat(marker["date"])
            for rows,kind in [(control,"race_control_messages"),(json.loads(supplement("weather.json").read_bytes()),"weather_data")]:
                for item in rows:
                    if item["session_key"]!=9971:raise ValueError("Supplement race mismatch")
                    elapsed=(datetime.fromisoformat(item["date"])-start).total_seconds()
                    if elapsed<0:continue
                    stamp=self.start_clock+elapsed
                    if kind=="weather_data":
                        row=dict(Time=stamp,Rainfall={0:False,1:True}.get(item.get("rainfall")),TrackTemp=item.get("track_temperature"),AirTemp=item.get("air_temperature"),Humidity=item.get("humidity"))
                    else:row=dict(Time=stamp,Message=item["message"])
                    events.append((stamp,kind,row))
        for feed,fields in FEEDS.items():
            for r in (src.get(feed) or {}).get("rows",[]) or []:
                if r["Time"] is not None:events.append((r["Time"],feed,{k:r.get(k) for k in ["Time",*fields]}))
        seen=set()
        for lap in laps:
            if lap["session_id"]!=session:raise ValueError("Lap identity mismatch")
            idx=lap["source_row_index"]; raw=src["laps"]["rows"][idx]
            if idx in seen or (raw["Time"],raw["DriverNumber"],raw["LapNumber"])!=(lap["lap_end_session_s"],lap["driver_number"],lap["lap_number"]):raise ValueError("Source linkage")
            seen.add(idx)
            row={k:lap[k] for k in LAP_FIELDS}
            events.append((raw["Time"],"lap",(row,{k:raw[k] for k in ("Time","DriverNumber","LapNumber","Position")})))
        for idx,r in enumerate(src["laps"]["rows"]):
            who=r["DriverNumber"]
            if who is None:continue
            if idx not in seen and r["Time"] is not None:events.append((r["Time"],"unconfirmed",(who,r["LapNumber"])))
            if idx not in seen:continue
            for i in (1,2,3):
                stamp=r[f"Sector{i}SessionTime"];duration=r[f"Sector{i}Time"]
                if stamp is not None and duration is not None:
                    events.append((stamp,"sector",(who,int(r["LapNumber"]),i,duration)))
        events.sort(key=lambda e:e[0])
        self._groups=[(t,[(e[1],e[2]) for e in g]) for t,g in itertools.groupby(events,key=lambda e:e[0])]
    def stream(self):return iter(self._groups)

class ReplayClock:
    def __init__(self,source):
        self._events=source.stream();self._next=next(self._events,None)
        self.now=self._next[0] if self._next else 0
    @property
    def complete(self):return self._next is None
    def advance(self,until,consume,stop=None):
        if until<self.now:raise ValueError("Clock cannot reverse")
        while self._next and self._next[0]<=until:
            stamp,group=self._next
            consume(stamp,group)  # durable decision commit before fetching the following group
            self.now=stamp
            self._next=next(self._events,None)
            if stop and stop(group):return
        if self._next:self.now=until

class Field:
    def __init__(self,archive):
        self.session=archive.session;self.distance=archive.distance;self.roster=dict(archive.roster)
        self.feeds={k:{"rows":[]} for k in FEEDS};self.raw={}
        self.laps=[];self.last={};self.cross={};self.sectors={};self.unconfirmed={};self.age_exposure={}
        self.time=min(0,next((t for t,_ in archive.stream()),0))
    def ingest(self,t,batch):
        if t<self.time:raise ValueError("Out-of-order event")
        self.time=t;changed=[]
        for kind,data in batch:
            if kind in FEEDS:self.feeds[kind]["rows"].append(data)
            elif kind=="sector":
                d,n,i,v=data;self.sectors[d,n,i]=v
            elif kind=="unconfirmed":
                d,n=data;self.unconfirmed[d]=(n,t)
            elif kind=="lap":
                r,raw=data;d=r["driver_number"];n=r["lap_number"]
                if (d,n) in self.cross or r["lap_end_session_s"]!=t:raise ValueError("Ambiguous lap")
                self.cross[d,n]=t;self.last[d]=r;self.laps.append(r)
                compound,age=r["compound"],r["tyre_life_laps"]
                if compound and age is not None:self.age_exposure[compound]=max(age,self.age_exposure.get(compound,0))
                self.raw[r["source_row_index"]]=raw;changed.append(d)
        return changed
    def origin(self,d):
        race=Race({**self.feeds,"laps":{"rows":self.raw}},self.laps,self.distance)
        s=race.prefix(d,self.last[d]["lap_number"]);s["name"]=self.roster[d][0];s["session"]=self.session
        s["age_exposure"]=dict(self.age_exposure)
        s["roster_size"]=len(self.roster)
        start=next((r["Time"] for r in self.feeds["session_status"]["rows"] if r["Status"]=="Started"),None)
        s["lane"]=pit_access(self.feeds["race_control_messages"]["rows"],start,s["stamp"])
        return s
    def tower(self):
        rows=sorted(self.last.values(),key=lambda r:(-r["lap_number"],r["lap_end_session_s"]))
        leader=rows[0] if rows else None
        def gap(r,other):
            if not other:return None
            n=min(r["lap_number"],other["lap_number"])
            a=self.cross.get((r["driver_number"],n));b=self.cross.get((other["driver_number"],n))
            return None if a is None or b is None else round(a-b,3)
        result=[]
        for i,r in enumerate(rows):
            d=r["driver_number"];n=r["lap_number"]
            result.append(dict(d=d,code=r["driver_code"],team=r["team"],lap=n,age=r["tyre_life_laps"],stint=r["stint_number"],
                tyre=r["compound"],time=r["lap_time_s"],pos=self.raw[r["source_row_index"]]["Position"],
                lead=gap(r,leader),ahead=gap(r,rows[i-1]) if i else None,
                behind=gap(rows[i+1],r) if i+1<len(rows) else None,
                laps_back=leader["lap_number"]-n,stamp=r["lap_end_session_s"],
                sectors=[self.sectors.get((d,n,k)) for k in (1,2,3)],
                status="UNCONFIRMED UPDATE" if self.unconfirmed.get(d,(0,-1))[1]>=r["lap_end_session_s"] else "LAST CROSSING"))
        result.extend(dict(d=d,code=v[0],team=v[1],status="UNCONFIRMED" if d in self.unconfirmed else "NO CONFIRMED LAP") for d,v in self.roster.items() if d not in self.last)
        return result
    def track(self):
        a=latest(self.feeds["track_status"]["rows"],self.time,["Status"])
        return TRACK.get(a["Status"],"UNKNOWN") if a else "UNKNOWN"



def pit_access(messages,start,cutoff):
    """Only an explicit release clears the corresponding restriction."""
    import re
    if start is None:return "UNKNOWN"
    parts={"LANE":"UNKNOWN","ENTRY":"UNKNOWN","EXIT":"UNKNOWN"}
    for row in sorted((r for r in messages if r.get("Time") is not None and start<=r["Time"]<=cutoff),key=lambda r:r["Time"]):
        msg=" ".join((row.get("Message") or "").upper().split())
        msg=msg.replace("PIT LANE ENTRY","PIT ENTRY").replace("PIT LANE EXIT","PIT EXIT")
        msg=msg.removeprefix("GREEN LIGHT - ").removeprefix("RED LIGHT - ")
        if not msg.startswith("PIT "):continue
        for part,state in re.findall(r"\bPIT (LANE|ENTRY|EXIT) (?:IS )?(?:NOW )?(OPENED|OPEN|CLOSED|UNKNOWN)\b",msg):
            parts[part]="OPEN" if state.startswith("OPEN") else state
    if "CLOSED" in parts.values():return "CLOSED"
    return parts["LANE"]
