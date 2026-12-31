"""Construct an RS1–RS3 origin from already released, confirmed observations."""
import re
DRIVERS = {"4":"Lando Norris", "81":"Oscar Piastri", "1":"Max Verstappen"}
TRACK = {"1":"GREEN", "2":"YELLOW", "4":"SAFETY CAR", "5":"RED FLAG", "6":"VSC", "7":"VSC ENDING"}

def latest(rows, t, fields):
    available = [r for r in rows if r["Time"] is not None and r["Time"] <= t]
    if not available:
        return None
    stamp = max(r["Time"] for r in available)
    tied = [r for r in available if r["Time"] == stamp]
    if len({tuple(r.get(f) for f in fields) for r in tied}) != 1:
        return None
    return tied[0]

def same_clear(rows, start, end):
    before = latest(rows,start,["Status"])
    return bool(before and before["Status"]=="1" and all(r["Status"]=="1" for r in rows if start<r["Time"]<=end))

class Race:
    def __init__(self,snapshot,laps,distance=58):
        self.scheduled_distance=distance
        self.snapshot=snapshot
        self.laps=laps
        self.origins={(r["driver_number"],r["lap_number"]):r for r in laps}
        if len(self.origins)!=len(laps):
            raise ValueError("Ambiguous origin")
    def prefix(self,driver,lap):
        origin=self.origins.get((driver,lap))
        if not origin or origin["lap_end_session_s"] is None:
            return {"driver":driver,"name":DRIVERS.get(driver,driver),"lap":lap,"error":"No confirmed timed origin"}
        t=origin["lap_end_session_s"]
        rows=[r for r in self.laps if r["lap_end_session_s"] is not None and r["lap_end_session_s"]<=t and
              (r["driver_number"]!=driver or r["lap_number"]<=lap)]
        rows.sort(key=lambda r:(r["lap_end_session_s"],r["driver_number"]))
        mine=[r for r in rows if r["driver_number"]==driver]
        feed=lambda k:[r for r in self.snapshot[k]["rows"] if r["Time"] is not None and r["Time"]<=t]
        track,weather,messages=feed("track_status"),feed("weather_data"),feed("race_control_messages")
        current=latest(track,t,["Status"])
        wx=latest(weather,t,["Rainfall","TrackTemp"])
        deleted=set()
        for msg in messages:
            # Observed deletion only. Final archived quality adjudications are not origin inputs.
            match=re.search(r"CAR\s+(\d+)\b.*?DELETED.*?\bLAP\s+(\d+)\b",msg["Message"] or "",re.I)
            if match: deleted.add((match[1],int(match[2])))
        def rain_at(end):
            w=latest(weather,end,["Rainfall"])
            return w["Rainfall"] if w and 0<=end-w["Time"]<=120 else None
        def green(r):
            a,b=r["lap_start_session_s"],r["lap_end_session_s"]
            return a is not None and b>a and same_clear(track,a,b) and r["track_status_raw"]=="1"
        def clean(r):
            return (green(r) and r["is_inlap"] is False and r["is_outlap"] is False and
                    r["is_race_start_lap"] is False and r["is_restart_lap"] is False and
                    (r["driver_number"],r["lap_number"]) not in deleted and r["lap_time_s"] is not None and r["lap_time_s"]>0)
        rain=rain_at(t)
        history=[]
        expected=lap
        expected_age=origin["tyre_life_laps"]
        for r in reversed(mine):
            if (r["lap_number"]!=expected or r["stint_number"]!=origin["stint_number"] or
                r["compound"]!=origin["compound"] or r["tyre_life_laps"] is None or
                r["tyre_life_laps"]!=expected_age or not clean(r) or rain is None or rain_at(r["lap_end_session_s"])!=rain or
                any(w["Rainfall"]!=rain for w in weather if r["lap_start_session_s"]<w["Time"]<=t)):
                break
            history.append([r["lap_number"],r["tyre_life_laps"],r["lap_time_s"]])
            expected-=1
            expected_age-=1
        history.reverse()
        by_key={(r["driver_number"],r["lap_number"]):r for r in rows}
        pit_samples=[]
        visits=[]
        for a in rows:
            if a["pit_in_session_s"] is None: continue
            who,n=a["driver_number"],a["lap_number"]
            b=by_key.get((who,n+1))
            if not b or b["pit_out_session_s"] is None or not (a["pit_in_session_s"]<b["pit_out_session_s"]<=t):continue
            lane=b["pit_out_session_s"]-a["pit_in_session_s"]
            if who==driver:visits.append(dict(lap=n,lane=lane))
            left,right=by_key.get((who,n-1)),by_key.get((who,n+2))
            if not left or not right or not (clean(left) and clean(right) and green(a) and green(b)):continue
            if rain is None or any(x["lap_time_s"] is None or x["lap_time_s"]<=0 or
                (who,x["lap_number"]) in deleted for x in (a,b)):continue
            if (left["stint_number"]!=a["stint_number"] or right["stint_number"]!=b["stint_number"] or
                a["stint_number"]==b["stint_number"] or any(rain_at(x["lap_end_session_s"])!=rain for x in (left,a,b,right))):continue
            # Estimate excess relative to the two adjacent uninterrupted pace proxies.
            excess=a["lap_time_s"]+b["lap_time_s"]-left["lap_time_s"]-right["lap_time_s"]
            if any(w["Rainfall"]!=rain for w in weather if left["lap_start_session_s"]<w["Time"]<=right["lap_end_session_s"]):continue
            pit_samples.append(dict(driver=who,lap=n,total=excess,lane=lane,pit_in=a["pit_in_session_s"],pit_out=b["pit_out_session_s"],
                                    exit_offset=b["pit_out_session_s"]-a["lap_end_session_s"]+a["lap_time_s"]-left["lap_time_s"],
                                    inlap_excess=a["lap_time_s"]-left["lap_time_s"],
                                    outlap_excess=b["lap_time_s"]-right["lap_time_s"]))
        raw=self.snapshot["laps"]["rows"][origin["source_row_index"]]
        if (raw["DriverNumber"],raw["LapNumber"],raw["Time"])!=(driver,lap,t): raise ValueError("Source linkage mismatch")
        ahead=[(t-r["lap_end_session_s"],r["driver_code"]) for r in rows if r["driver_number"]!=driver and r["lap_number"]==lap and r["lap_end_session_s"]<t]
        distance=self.scheduled_distance-len({m["Time"] for m in messages if m["Message"]=="ABORTED START"})
        stints=[]
        for r in mine:
            if not stints or (stints[-1]["stint"],stints[-1]["compound"],stints[-1]["end"]+1)!=(r["stint_number"],r["compound"],r["lap_number"]):
                stints.append(dict(stint=r["stint_number"],compound=r["compound"],start=r["lap_number"],end=r["lap_number"]))
            else:stints[-1]["end"]=r["lap_number"]
        return dict(driver=driver,name=DRIVERS.get(driver,driver),code=origin["driver_code"],team=origin["team"],lap=lap,distance=distance,
                    remaining=distance-lap,position=raw["Position"],age=origin["tyre_life_laps"],compound=origin["compound"],
                    stint=origin["stint_number"],compounds=sorted({r["compound"] for r in mine if r["compound"]}),
                    track=TRACK.get(current["Status"],"UNKNOWN") if current else "UNKNOWN",rain=rain,
                    temperature=wx["TrackTemp"] if wx and t-wx["Time"]<=120 else None,stamp=t,
                    weather_age=t-wx["Time"] if wx else None,history=history,visits=visits,pit_samples=pit_samples,
                    ahead=min(ahead) if ahead else None,stints=stints,source_row=origin["source_row_index"],
                    trace_complete=len({r["lap_number"] for r in mine})==lap,
                    on_pit_boundary=origin["is_inlap"] is not False or origin["is_outlap"] is not False)
