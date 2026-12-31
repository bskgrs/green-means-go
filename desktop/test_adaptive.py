"""Analytic and chronology checks for the desktop policy. No scientific validation data."""
import copy
import tempfile
import unittest
from types import SimpleNamespace

import numpy as np
from adaptive import candidates, context, draws, fresh, kernel, model, plan, schedule, traffic
from live import AdaptiveSession
from journal import encoded
from policy import environment, matched, released_environment, rollout
from strategy import DEFAULT
from timing import Archive


def origin():
    return dict(driver="4",stamp=500.,lap=5,distance=14,remaining=9,age=5,compound="INTERMEDIATE",
                compounds=["INTERMEDIATE"],rain=False,temperature=20.,pit_samples=[],
                history=[[k,k,90.-k/2] for k in range(1,6)])


class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        self.o=origin()
        self.ctx=context(self.o,[])
        self.params=dict(DEFAULT,finish=True)
        self.i=dict(action="Rival stays out",train=2.,delay=3.,service=3.)
        self.m=model(self.o,self.ctx,self.params)
        self.w=draws(self.m)
        self.env=environment(self.m)

    def test_shared_change_two_distinct_drivers(self):
        peers=[dict(self.o,driver=d) for d in ["1","81"]]
        ctx=context(self.o,peers)
        self.assertEqual(ctx["shared"],-.5)
        self.assertAlmostEqual(model(self.o,ctx,self.params)["local"],0.)

    def test_future_peer_and_rain_change_excluded(self):
        self.assertIsNone(context(self.o,[dict(self.o,stamp=501),dict(self.o,rain=True)])["shared"])

    def test_persistence_bound(self):
        self.assertLessEqual(kernel(1e6,4),4)
        self.assertGreater(kernel(4,4),kernel(1,4))
        self.assertLess(kernel(8,4)-kernel(4,4),kernel(4,4))

    def test_common_track_component_survives_tyre_change(self):
        old=self.w
        shifted=dict(old,common=old["common"]+2)
        for stops in ([],[(6,"WET")],[(6,"MEDIUM"),(12,"HARD")]):
            np.testing.assert_allclose(schedule(self.m,shifted,stops)-schedule(self.m,old,stops),2)

    def test_missing_compound_contrast_scenario_only(self):
        p=plan(self.o,None,self.ctx,[],self.params,self.i)
        self.assertEqual(len(p[4]),5)
        self.assertEqual(p[-1],"INTERMEDIATE")
        self.assertIn("stress",p[4]["SOFT"]["basis"][2])

    def test_inventory_and_finish(self):
        self.m["p"]=dict(self.params,inventory=False)
        rows=candidates(self.o,self.m,self.w,"MEDIUM",[],self.i)["rows"]
        self.assertEqual([x["lap"] for x in rows],[None])

    def test_fixed_two_stop_direct_reconstruction(self):
        stops=[(8,"HARD"),(11,"MEDIUM")]
        out,events,_=rollout(self.m,[],self.i,self.env,fixed=stops,w=self.w)
        np.testing.assert_allclose(out,schedule(self.m,self.w,stops).cumsum(axis=1))
        self.assertEqual([(e["lap"],e["compound"],e["age"],e["stint"]) for e in events if e["lap"] in (9,12)],[(9,"HARD",1,2),(12,"MEDIUM",1,3)])
        self.assertEqual([e["lap"] for e in events if e["executed"]],[8,11])

    def test_known_optima(self):
        w=dict(self.w,old=self.w["old"]*0,gain=self.w["gain"]*0,age=self.w["age"]*0,loss=self.w["loss"]*0+5)
        z=candidates(self.o,self.m,w,"INTERMEDIATE",[],self.i)
        self.assertEqual(z["best"],9)
        z=candidates(self.o,self.m,dict(w,gain=w["gain"]+10),"INTERMEDIATE",[],self.i)
        self.assertEqual(z["best"],1)

    def test_opponent_response_changes_paired_cost(self):
        q=dict(code="VER",gap=22.,relative_pace=0.,common_lap=5,feasible_laps=[6],pit=[20,23,26],teammate=False,level=88.)
        for action,delay in (("Rival stays out",3.),("Cover next entry",0.)):
            self.assertEqual(traffic(1,[q],23,action,self.i,5),delay)
        w=dict(self.w,loss=np.full(len(self.w["loss"]),23.))
        def pit_cost(action):
            v=candidates(self.o,self.m,w,"INTERMEDIATE",[q],dict(self.i,action=action))
            return next(x["mean"] for x in v["rows"] if x["k"]==1)
        self.assertAlmostEqual(pit_cost("Rival stays out")-pit_cost("Cover next entry"),3.)
        _,e,_=rollout(self.m,[q],self.i,self.env,fixed=[],w=w)
        self.assertIn("VER",e[1]["projected_crossing_gaps_s"])
        self.assertFalse(e[2]["projected_crossing_gaps_s"])

    def test_replanning_separate_from_execution(self):
        m=dict(self.m,first_action="STRATEGIES INDETERMINATE",first_plan=8,first_compound="HARD")
        _,decisions,_=rollout(m,[],self.i,self.env)
        self.assertEqual(decisions[0]["planned"],8)
        self.assertIsNone(decisions[0]["executed"])
        self.assertEqual(len(decisions),9)
        self.assertNotEqual([x["planned"] for x in decisions],[8]*9)

    def test_simulated_future_mutation_invariance(self):
        a=rollout(self.m,[],self.i,self.env)
        changed=copy.deepcopy(self.env);changed["rain"][5:]=True;changed["delay"][5:]=50.
        b=rollout(self.m,[],self.i,changed)
        self.assertEqual(a[1][:5],b[1][:5])
        self.assertEqual(a[1][5]["executed"],b[1][5]["executed"])
        np.testing.assert_array_equal(a[0][:,:5],b[0][:,:5])

    def test_stale_after_intervening_caution(self):
        field=SimpleNamespace(last={"4":dict(lap_number=5,lap_end_session_s=500)},feeds={
            "weather_data":{"rows":[dict(Time=495,Rainfall=False,TrackTemp=20)]},
            "track_status":{"rows":[dict(Time=400,Status="1")]}},unconfirmed={},track=lambda:"GREEN")
        md=dict(origin=5,level=89,rain=False)
        self.assertTrue(fresh(field,"4",md,510))
        self.assertFalse(fresh(field,"4",md,590))
        field.feeds["track_status"]["rows"].extend([dict(Time=502,Status="4"),dict(Time=505,Status="1")])
        self.assertFalse(fresh(field,"4",md,510))

    def test_common_observed_scenario_and_red_stop(self):
        rows={n:dict(lap_end_session_s=n*90) for n in range(5,15)}
        field=SimpleNamespace(feeds={"track_status":{"rows":[dict(Time=0,Status="1"),dict(Time=495,Status="4")]},
            "weather_data":{"rows":[dict(Time=n*90,Rainfall=False,TrackTemp=20.) for n in rows]}})
        env,_=released_environment(field,rows,self.m)
        self.assertAlmostEqual(env["delay"][0],12.5)
        self.assertAlmostEqual(env["pit_factor"][0],.825)
        field.feeds["track_status"]["rows"].append(dict(Time=500,Status="5"))
        env,note=released_environment(field,rows,self.m)
        self.assertIsNone(env);self.assertIn("interruption",note)

    def test_missing_horizon_unavailable(self):
        field=SimpleNamespace(laps=[dict(driver_number="4",lap_number=n) for n in (5,7,8)])
        self.assertIn(6,matched(field,"4",dict(model=self.m))["missing"])

    def test_decision_bytes_and_branch_invariant_to_future_driver_data(self):
        archive=Archive("2025-01-R")
        modified=copy.deepcopy(archive);cutoff=5753.547
        for stamp,group in modified._groups:
            if stamp>cutoff:
                for kind,row in group:
                    if kind=="lap" and row[0]["driver_number"]=="4":
                        row[0]["lap_time_s"]=500.;row[0]["compound"]="WET"
        with tempfile.TemporaryDirectory() as folder:
            sessions=[AdaptiveSession(source,"4",folder) for source in (archive,modified)]
            try:
                for s in sessions:s.clock.advance(cutoff,s.consume)
                a,b=sessions
                self.assertEqual(a.journal.prev,b.journal.prev)
                self.assertEqual(a.branch,b.branch)
                original=copy.deepcopy(a.branch);record=copy.deepcopy(a.records[-1])
                a.step();self.assertEqual(original,a.branch)
                self.assertEqual(encoded(a.journal.records()[-2]),encoded(record))
            finally:
                for s in sessions:s.journal.con.close()

if __name__=="__main__":unittest.main()
