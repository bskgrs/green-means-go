"""Read pinned local FastF1 caches for display. No telemetry enters the strategy fit."""
import hashlib
import pickle
import numpy as np
import pandas as pd

from season import EVENTS
FILES={sid:(e["cache"],e["telemetry"].get("position_data"),e["telemetry"].get("car_data")) for sid,e in EVENTS.items()}
class Telemetry:
    def __init__(self,session,root,origin,start_clock=None):
        from season import feed
        participants={str(r["driver_number"]) for r in feed(session,"drivers")}
        directory,ph,ch=FILES[session];self.feeds={};self.missing=[]
        zero=pd.Timestamp(origin)
        if session=="2025-09-R" and start_clock is not None:
            from season import supplement
            self.feeds={"pos":{},"car":{}}
            self.missing=["car_data"]
            with np.load(supplement("positions.npz"),allow_pickle=False) as data:
                for who in participants:
                    rows=data[who]
                    rows=rows[np.argsort(rows[:,0],kind="stable")]
                    valid=~pd.Index(rows[:,0]).duplicated(keep=False)
                    self.feeds["pos"][who]=(rows[valid,0]+start_clock,rows[valid,1:])
            return
        for name,expected,fields,tag in [("position_data",ph,["X","Y"],"pos"),("car_data",ch,["Speed","nGear","Throttle"],"car")]:
            p=root/".cache/fastf1/2025"/directory/(name+".ff1pkl")
            self.feeds[tag]={}
            if not expected or not origin or not p.exists():self.missing.append(name);continue
            data=p.read_bytes()
            if hashlib.sha256(data).hexdigest()!=expected:raise ValueError("Unverified telemetry cache: "+name)
            for who,frame in pickle.loads(data)["data"].items():
                if str(who) not in participants:continue
                valid=frame.loc[frame["Source"].eq(tag)].dropna(subset=["Date",*fields]).copy()
                valid=valid.sort_values("Date",kind="stable")
                valid=valid.loc[~valid["Date"].duplicated(keep=False)]
                t=(pd.to_datetime(valid["Date"],utc=True)-zero).dt.total_seconds().to_numpy()
                self.feeds[tag][who]=(t,valid[fields].to_numpy())
    def at(self,now,driver):
        markers={};trail=[];car=None
        for tag,streams in self.feeds.items():
            for who,(times,values) in streams.items():
                if tag=="car" and who!=driver:continue
                end=int(times.searchsorted(now,side="right"));i=end-1
                if i<0:continue
                if tag=="pos" and who==driver:
                    start=int(times.searchsorted(now-160))
                    # Only released coordinates. Decimate for display, never interpolate.
                    for j in range(start,end,4):
                        v=values[j]
                        if v.any():trail.append((times[j],*v))
                if now-times[i]>2:continue
                if tag=="car":car=values[i].tolist()
                elif values[i].any():markers[who]=values[i].tolist()
        return markers,trail,car

