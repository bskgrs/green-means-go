"""v0.3 checks with controlled pit and race clocks and independent source summaries."""
import copy
import csv
import hashlib
import json
import statistics as st
import unittest
from threading import Event
from unittest.mock import patch

import numpy as np
from adaptive import candidates, context, draws, model
from grid import compare, prepare, race, response
from pitcrew import ROOT, MANIFEST, bind, population, sources, statistics, unique, pit_worlds
from strategy import DEFAULT
from test_adaptive import origin

def crew(d="4"):
    return dict(driver=d,groups={"A":[2.,2.],"B":[2.,8.]},circuit_nonservice=[3.]*3,raw_total=[5.]*3)

def fixture(end=10,offset=2.):
    data={}
    for d,team,stamp in [("4","McLaren",500.),("1","Ferrari",500.-offset)]:
        o=origin();o.update(driver=d,distance=end,remaining=end-5,crew=crew(d))
        m=model(o,context(o,[]),dict(DEFAULT,finish=True))
        m.update(level=90.,shared=0.,local=0.,level_band=[90.,90.],sd=0.,stint=1)
        data[d]=dict(model=m,lap=5,stamp=stamp,code=d,team=team,stint=1,window=[])
    return dict(driver="4",cutoff=500.,distance=end,cars=data,excluded={})

def controlled(s,adv=2.,loss=5.,peer_pace=90.):
    p,shared=prepare(s,32,"Team empirical",2.5)
    shared.fill(0)
    for d,x in p.items():
        x["levels"].fill(90 if d=="4" else peer_pace);x["median_loss"]=loss
        x["m"]["p"]=dict(x["m"]["p"],advantage=adv if d=="4" else 0.,tolerance=0)
        x["gain"].fill(adv if d=="4" else 0.)
        x["noise"].fill(0)
        x["factors"]=[(np.full(32,loss),np.full(32,2.),"fixture")]*2
    return p,shared

class PitGridTests(unittest.TestCase):
    def test_source_season_manifest_and_definitions(self):
        self.assertEqual(hashlib.sha256((ROOT/"manifest.json").read_bytes()).hexdigest(),MANIFEST)
        with (ROOT/"dhl-2023.csv").open(encoding="utf-8-sig") as f:rows=list(csv.DictReader(f))
        self.assertEqual({x["Season"] for x in rows},{"2023"})
        self.assertEqual(sum(float(x["duration"])>0 for x in rows),697)
        raw=json.loads((ROOT/"mel-pit.json").read_bytes())
        self.assertEqual(len(raw),82);self.assertEqual(len(sources()[1]["mel"]),34)
        self.assertTrue(any(x["lane_duration"] and x["stop_duration"] is None for x in raw))

    def test_mclaren_independent_statistics_and_tail(self):
        with (ROOT/"dhl-2023.csv").open(encoding="utf-8-sig") as f:
            xs=[float(x["duration"]) for x in csv.DictReader(f) if x["team"]=="McLaren"]
        a=statistics("mel","McLaren")
        self.assertEqual((a["n"],a["events"]),(71,20))
        self.assertAlmostEqual(a["mean"],st.mean(xs));self.assertAlmostEqual(a["sd"],st.stdev(xs))
        self.assertEqual(a["median"],st.median(xs));self.assertEqual(a["maximum"],42.57)
        self.assertEqual(a["slow_fraction"],sum(x>5 for x in xs)/len(xs))
        self.assertEqual(sum(map(len,population("suz","McLaren").values())),77)

    def test_dedup_and_ambiguous_stop_rejected(self):
        self.assertEqual(unique([("a",1),("a",1)]),{"a":1})
        with self.assertRaises(ValueError):unique([("a",1),("a",2)])

    def test_team_transfer_and_cutoff(self):
        self.assertFalse(population("mel","Racing Bulls"));self.assertTrue(population("mel","Haas F1 Team"))
        self.assertFalse({"mel","sha","suz"} & population("mel","McLaren").keys())
        self.assertEqual({"mel","sha","suz"} & population("suz","McLaren").keys(),{"mel","sha"})

    def test_lane_match_and_future_mutation(self):
        row=dict(driver="4",lap=1,total=20.,lane=22.,pit_in=90.,pit_out=112.)
        s=dict(team="McLaren",driver="4",stamp=115.,pit_samples=[row])
        database={"mel":{("4",1):("McLaren",3.,100.,22.),("4",2):("McLaren",55.,200.,60.)}}
        with patch("pitcrew.sources",return_value=([],database,{"mel":0})),patch("pitcrew.population",return_value={}):
            a=bind(s,"2025-01-R",0)
            database["mel"]["4",2]=("McLaren",999.,200.,999.)
            self.assertEqual(a,bind(s,"2025-01-R",0))
            self.assertEqual(a["circuit_nonservice"],[17.])
            self.assertEqual(bind(dict(s,stamp=110.),"2025-01-R",0)["circuit_nonservice"],[])
            self.assertEqual(bind(dict(s,pit_samples=[dict(row,lane=35.)]),"2025-01-R",0)["circuit_nonservice"],[])

    def test_service_replacement_identity_and_variation(self):
        a,s,_=pit_worlds(crew(),DEFAULT,192)
        np.testing.assert_allclose(a,3+s)
        self.assertEqual(set(s),{2.,8.})
        self.assertFalse(np.array_equal(s,pit_worlds(crew(),DEFAULT,192,1)[1]))
        b,_,_=pit_worlds(crew(),dict(DEFAULT,service_mode="Manual service",manual_service=7.),32)
        np.testing.assert_equal(b,np.full(32,10.))

    def test_unmatched_total_never_charged_twice(self):
        a,s,_=pit_worlds(dict(crew(),circuit_nonservice=[]),DEFAULT,32)
        self.assertTrue((a==5).all() and (s==0).all())

    def test_pit_service_can_reverse_preferred_timing(self):
        o=origin();m=model(o,context(o,[]),dict(DEFAULT,finish=True))
        w=draws(m);w.update(gain=np.ones(192),age=np.zeros(192),old=np.zeros_like(w["old"]))
        i=dict(action="Rival stays out")
        for service,k in [(2.,1),(8.,9)]:
            w["loss"]=pit_worlds(crew(),dict(DEFAULT,service_mode="Manual service",manual_service=service),192)[0]
            self.assertEqual(candidates(o,m,w,o["compound"],[],i)["best"],k)

    def test_asynchronous_pair_and_lapped_finish(self):
        s=fixture(end=12);p,z=controlled(s,peer_pace=145.)
        a,cars,events,err=race(s,p,z,0,"Independent pace","Adaptive",{})
        self.assertIsNone(err);self.assertLess(cars["1"].lap,a.lap)
        self.assertEqual([e[0] for e in events],sorted(e[0] for e in events))
        self.assertNotEqual(cars["1"].stamp,a.stamp)
        self.assertEqual(cars["1"].status,"CHEQUERED IN SUBFIELD")

    def test_response_and_retirement(self):
        self.assertTrue(response("Cover undercut",True,-1,0,True,False))
        self.assertFalse(response("Overcut",True,-1,0,True,True))
        s=fixture();p,z=controlled(s)
        _,cars,_,_=race(s,p,z,0,"Independent pace","Adaptive",{},retire={"1":7})
        self.assertEqual((cars["1"].lap,cars["1"].status),(7,"SCENARIO RETIREMENT"))

    def test_slow_service_removes_undercut(self):
        s=fixture(end=8);p,z=controlled(s,adv=4,loss=5.)
        def order_after_stop(service):
            p["4"]["factors"][0]=(np.full(32,3.+service),np.full(32,service),"test")
            a,cars,_,_=race(s,p,z,0,"No response","Pit now",{},fixed={6:"INTERMEDIATE"})
            return cars["1"].crossings[8]-a.crossings[8]
        self.assertGreater(order_after_stop(2),0);self.assertLess(order_after_stop(12),0)

    def test_opponent_cover_reverses_same_distance_gap_preference(self):
        s=fixture(end=9,offset=1)
        s["cars"]["1"]["team"]="McLaren"
        p,z=controlled(s,adv=1,loss=3,peer_pace=91)
        def outcome(policy,arm):
            own,cars,_,err=race(s,p,z,0,policy,arm,{})
            peer=cars["1"]
            self.assertIsNone(err);self.assertEqual((own.lap,peer.lap),(9,9))
            return own.stamp-peer.stamp,[x[0] for x in peer.stops]
        early,stops=outcome("Independent pace","Pit now")
        defer,_=outcome("Independent pace","Wait one")
        self.assertEqual(stops,[]);self.assertAlmostEqual(early-defer,.24586742288636)
        cover,stops=outcome("Cover undercut","Pit now")
        hold,no_entry=outcome("Cover undercut","Wait one")
        self.assertEqual((stops,no_entry),([8],[]))
        self.assertAlmostEqual(cover-hold,-2.75413257711364)

    def test_condition_scenarios_change_elapsed_time(self):
        s=fixture(end=12);p,z=controlled(s)
        def lap_time(condition):
            a,_,_,err=race(s,p,z,0,"Independent pace","Wait one",{},conditions=condition)
            self.assertIsNone(err)
            return a.stamp
        self.assertGreater(lap_time("SC stress"),lap_time("VSC stress"))
        self.assertGreater(lap_time("VSC stress"),lap_time("Origin conditions"))

    def test_deterministic_pairing_and_cancellation(self):
        s=fixture();v=compare(s,challenger="Wait one")
        self.assertEqual(v["mean"],0);self.assertEqual(v["quantiles"],[0.,0.,0.])
        self.assertEqual(v,compare(copy.deepcopy(s),challenger="Wait one"))
        self.assertEqual(v["classification"],"UNAVAILABLE")
        e=Event();e.set();self.assertEqual(compare(s,cancel=e)["status"],"CANCELLED")

    def test_insufficient_field_abstains(self):
        s=fixture();s["cars"].pop("1");self.assertEqual(compare(s)["status"],"UNAVAILABLE")
