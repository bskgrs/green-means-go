import copy,sqlite3,tempfile,unittest
from pathlib import Path
import numpy as np
from strategy import evaluate,DEFAULT,simulate,estimate
from decisions import decision
from timing import Archive,ReplayClock,Field,BASE
from session import Session,review
from journal import encoded
from telemetry import Telemetry
REPO=BASE if (BASE/"outputs/runs").exists() else Path("C:/Projects/green-means-go")
class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive=Archive("2025-01-R",REPO)
        cls.temp=tempfile.TemporaryDirectory();cls.s=Session(cls.archive,"4",cls.temp.name)
        cls.origin=6747.965;cls.s.clock.advance(cls.origin,cls.s.consume)
    @classmethod
    def tearDownClass(cls):
        cls.s.journal.con.close();cls.temp.cleanup()
    def test_selected_origin(self):
        o=self.s.record["origin"];self.assertEqual((o["code"],o["lap"],o["age"],o["track"]),("NOR",23,23,"GREEN"))
        self.assertEqual(len(self.s.record["rows"]),33)
    def test_clock_release(self):
        class Source:
            def stream(self):return iter([(2,[1]),(4,[2]),(7,[3])])
        clock=ReplayClock(Source());received=[]
        clock.advance(4,lambda t,b:received.extend(b));self.assertEqual(received,[1,2])
        with self.assertRaises(ValueError):clock.advance(3,lambda t,b:None)
    def test_future_mutation(self):
        alt=copy.deepcopy(self.archive)
        for t,batch in alt._groups:
            if t<=self.origin:continue
            for k,v in batch:
                if k=="lap":v[0].update(lap_time_s=999.,compound="WET",pit_in_session_s=t);v[1]["Position"]=99
                elif k=="track_status":v["Status"]="5"
                elif k=="weather_data":v["Rainfall"]=None
        session=Session(alt,"4",self.temp.name)
        try:
            session.clock.advance(self.origin,session.consume)
            self.assertEqual(session.journal.prev,self.s.journal.prev)
            self.assertEqual(session.record,self.s.record)
        finally:session.journal.con.close()
    def test_all_drivers(self):
        f=self.s.field;rows=f.tower();self.assertEqual(len(rows),20);self.assertEqual(len(set(r["d"] for r in rows)),20)
        self.assertTrue(all(r.get("stamp",0)<=self.origin for r in rows))
        self.assertEqual(set(f.last),set(self.s.models))
        self.assertTrue(any("NO CONFIRMED" in r["status"] or "UNCONFIRMED" in r["status"] for r in rows))
    def test_sector_cutoff(self):
        f=Field(self.archive);f.ingest(1,[("sector",("4",1,1,20))])
        self.assertNotIn(("4",1,2),f.sectors)
    def test_journal(self):
        self.assertEqual(len(self.s.journal.records()),len(self.s.records))
        with self.assertRaises(sqlite3.IntegrityError):self.s.journal.con.execute("UPDATE decisions SET lap=2")
        with self.assertRaises(sqlite3.IntegrityError):self.s.journal.append(self.s.record)
    def test_rebuild_from_committed_inputs(self):
        r=self.s.record;s=r["origin"];other=decision(s,evaluate(s,r["assumptions"],False),r["peers"],r["assumptions"],r["interaction"])
        for key in ("recommendation","rows","fork","scenarios"):self.assertEqual(other[key],r[key])
    def test_protected_postrace(self):
        with self.assertRaises(ValueError):self.s.review()
    def test_fork_bindings(self):
        self.s.fork(1);f=self.s.journal.read_fork()["fork"];self.assertEqual(f["stop"],24)
        self.assertAlmostEqual(f["mean"][-1],self.s.record["rows"][0]["mean"],8)
        with self.assertRaises(sqlite3.IntegrityError):self.s.fork(2)
    def test_counterfactual_separation(self):
        r=self.s.record;f=copy.deepcopy(self.s.field);before=encoded(r["fork"])
        last=copy.deepcopy(f.last["4"]);last.update(lap_number=57,lap_end_session_s=11000.)
        f.laps.append(last);v=review(f,"4",[r]);last["lap_end_session_s"]+=500;w=review(f,"4",[r])
        self.assertEqual(before,encoded(w["fork"]["fork"]));self.assertAlmostEqual(w["gain"][1]-v["gain"][1],500.)
    def test_known_optima(self):
        s={**self.s.record["origin"],"history":[[i,i,90.] for i in range(4,11)],"remaining":7,"lap":10,"age":10,"pit_samples":[]}
        for gain,k in ((5,1),(-5,6)):
            m=evaluate(s,{"advantage":gain,"tolerance":.01},False);self.assertEqual(m["best"],k)
    def test_competitor_and_box(self):
        s=self.s.record["origin"];base=evaluate(s,{},False)
        peer=dict(driver="81",code="PIA",team=s["team"],common_lap=23,gap=-1.,relative_pace=0.,level=90.,trend=.1,window=[[24,26]],feasible_laps=[24,25],pit=base["pit"],lap=23,teammate=True)
        r=decision(s,base,[peer],DEFAULT,dict(action="Cover next entry",train=2.,delay=1.,service=3.))
        self.assertEqual(r["details"][0]["queue_s"],2.)
        self.assertEqual(r["details"][0]["traffic_s"],1.)
        self.assertEqual(set(r["exchange"]),{"Undercut","Overcut"})
        self.assertAlmostEqual(r["rows"][0]["mean"]-base["rows"][0]["mean"],3.)
    def test_missing_inventory_and_support(self):
        self.assertFalse(evaluate(self.s.record["origin"],{"inventory":False})["rows"])
        self.assertFalse(evaluate({**self.s.record["origin"],"track":"VSC"})["rows"])
        self.assertFalse(evaluate({**self.s.record["origin"],"history":[]})["rows"])
    def test_short_history_scenario_is_separate(self):
        from decisions import short_history_preview
        s={**self.s.record["origin"],"history":self.s.record["origin"]["history"][-1:]}
        self.assertFalse(evaluate(s)["rows"])
        r=short_history_preview(s,DEFAULT)
        self.assertTrue(r["rows"]);self.assertEqual(r["recommendation"],"CONDITIONAL SCENARIO ONLY")
    def test_readonly_reopen(self):
        from reviewer import read_saved
        records,summary=read_saved(self.s.journal.path)
        self.assertEqual(records[-1],self.s.record);self.assertIsNone(summary)
    def test_release_failure_stops_clock(self):
        clock=ReplayClock(self.archive);old=clock.now
        with self.assertRaises(IOError):clock.advance(old+1000,lambda *_:(_ for _ in ()).throw(IOError("journal failed")))
        self.assertEqual(clock.now,old)
    def test_position_cutoff(self):
        tel=Telemetry(self.archive.session,REPO,self.archive.utc_origin)
        a=tel.at(self.origin,"4")
        self.assertGreater(len(a[0]),0);self.assertIsNotNone(a[2])
        for streams in tel.feeds.values():
            for t,v in streams.values():v[t>self.origin]=0
        self.assertEqual(a,tel.at(self.origin,"4"))
    def test_japan(self):
        archive=Archive("2025-03-R",REPO)
        self.assertEqual(archive.distance,53);self.assertEqual(len(archive.roster),20)
        f=Field(archive);clock=ReplayClock(archive);clock.advance(5000,f.ingest)
        self.assertGreater(len(f.last),0);self.assertTrue(all(r["lap_end_session_s"]<=5000 for r in f.laps))
if __name__=="__main__":unittest.main(verbosity=2)

