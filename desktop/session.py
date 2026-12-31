"""Orchestrate release, model, durable commitment, and a separately gated evaluator."""
from timing import Field,ReplayClock,CATALOG
from decisions import compact,decision,opponent_evidence,short_history_preview
from strategy import evaluate,DEFAULT
from journal import Journal

class Session:
    def __init__(self,archive,driver,folder=None):
        self.clock=ReplayClock(archive);self.field=Field(archive);self.driver=driver
        self.journal=Journal(folder);self.models={};self.record=None;self.records=[]
        self.params=dict(DEFAULT)
        self.interaction=dict(action="Rival stays out",train=2.,delay=1.,service=3.)
    def consume(self,stamp,group):
        drivers=self.field.ingest(stamp,group)
        own=None
        for d in drivers:
            s=self.field.origin(d);base=evaluate(s,self.params if d==self.driver else None,pace_bands=False)
            self.models[d]=compact(base,s["lap"])
            self.models[d]["visits"]=len(s["visits"])
            self.models[d]["rain"]=s["rain"]
            if d==self.driver:own=s,base
        if own:
            s,base=own;others=opponent_evidence(self.field,self.driver,self.models)
            rec=decision(s,base,others,dict(self.params),dict(self.interaction))
            rec["session"]=self.field.session
            rec["source_hashes"]=list(CATALOG[self.field.session][3:])
            rec["field_at_origin"]=self.field.tower()
            self.journal.append(rec);self.records.append(rec);self.record=rec
    def step(self):
        self.clock.advance(float("inf"),self.consume,lambda g:any(k=="lap" and x[0]["driver_number"]==self.driver for k,x in g))
    def advance(self,dt):self.clock.advance(self.clock.now+dt,self.consume)
    def preview(self,params,interaction,short=False):
        if not self.record:return None
        s=self.record["origin"]
        base=evaluate(s,params,pace_bands=False)
        if short and base["reason"].startswith("Need five adjacent") and s["history"]:
            return short_history_preview(s,params)
        return decision(s,base,self.record["peers"],params,interaction)
    def review(self):
        if not self.clock.complete:raise ValueError("Post-race review opens after all events")
        records=self.journal.records()
        out=review(self.field,self.driver,records)
        manual=self.journal.read_fork()
        if manual:out["analyst"]=review(self.field,self.driver,[manual])
        from classification import final_result
        out["official"]=final_result(self.field.session,self.driver)
        self.journal.finish(dict(session=self.field.session,driver=self.driver,official=out["official"],
            observed_pits=out["observed_pits"],observed=out["actual"],observed_remaining_s=out["elapsed"],
            gmg_fork=out["fork"]["fork"] if out["fork"] else None,observed_minus_gmg_s=out["gain"],
            analyst_fork=manual["fork"] if manual else None,scope="Frozen ex-ante one-stop simulation; observed contrast is noncausal."))
        return out
    def fork(self,k):
        r=self.record
        if not r or self.clock.complete or self.clock.now!=r["origin"]["stamp"]:raise ValueError("Step to a current managed-driver origin first")
        s=r["origin"]
        if not any(x["k"]==k for x in r["rows"]):raise ValueError("Choose a feasible plan")
        f=decision(s,evaluate(s,r["assumptions"],pace_bands=False),r["peers"],r["assumptions"],r["interaction"],selected_k=k)
        f["session"]=r["session"];f["policy"]="USER_SELECTED_EX_ANTE";self.journal.lock_fork(f)

def review(field,driver,records):
    mine=[r for r in field.laps if r["driver_number"]==driver]
    last=mine[-1] if mine else None
    actual=[dict(lap=r["lap_number"],stamp=r["lap_end_session_s"],compound=r["compound"],pit=r["is_inlap"] is True) for r in mine]
    fork=next((rec for rec in records if rec["fork"]),None)
    result=dict(actual=actual,position=field.raw[last["source_row_index"]]["Position"] if last else None,
        observed_pits=[r["lap"] for r in actual if r["pit"]],fork=fork,elapsed=None,gain=None)
    if fork and last and last["lap_number"]==fork["origin"]["distance"]:
        elapsed=last["lap_end_session_s"]-fork["origin"]["stamp"];q=fork["fork"]["quantiles"][-1]
        result.update(elapsed=elapsed,gain=[elapsed-q[2],elapsed-q[1],elapsed-q[0]])
    return result

