"""Controlled strategy relationships for the native pit wall."""
import copy
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from grid import compare,race
from adaptive import context,model,draws,traffic,candidates
from intervention import (queue_delay,margin_guard,scaled_loss,surface_penalty,
                          control_card,age_stress,peer_paths,crossovers,evaluate,rival_trials)
from test_pit_grid import fixture,controlled
from test_adaptive import origin
from strategy import DEFAULT
from live import unsupported,AdaptiveSession
from timing import Archive

class InterventionTests(unittest.TestCase):
    def setUp(self):
        self.x=fixture(end=10,offset=0)
        self.m=self.x["cars"]["4"]["model"]
        self.s=origin()
        self.s.update(distance=10,remaining=5,session="2025-01-R",age_exposure={"INTERMEDIATE":12})
        self.i=dict(action="Rival stays out",train=2.,delay=3.,service=3.)
        self.w=draws(self.m)
        self.w.update(gain=np.full(192,2.),old=np.zeros((192,5)),age=np.zeros(192),loss=np.full(192,5.))
        self.w["common"].fill(90.)
        self.w["shifts"]["INTERMEDIATE"].fill(0.)
    def test_faster_fresh_set_does_not_pay_for_stop(self):
        self.w["loss"].fill(10.)
        ans=candidates(self.s,self.m,self.w,"INTERMEDIATE",[],self.i)
        self.assertEqual(ans["best"],5)
        self.assertAlmostEqual(ans["rows"][0]["regret"],2.)
    def test_traffic_reverses_time_preference(self):
        q=dict(common_lap=5,gap=1.,relative_pace=3.,teammate=False)  # Rejoin 1 s behind now vs 2 s ahead after waiting.
        def best(peers):return candidates(self.s,self.m,self.w,"INTERMEDIATE",peers,self.i)["best"]
        self.assertEqual(best([]),1)
        self.assertEqual(best([q]),2)
    def test_queue_changes_optimal_lap(self):
        gap=np.array([-1.,2.])
        costs=np.array([90.,91.])
        self.assertEqual(costs.argmin(),0)
        self.assertEqual((costs+queue_delay(gap,3.)).argmin(),1)
        self.assertEqual(queue_delay(gap,3.).tolist(),[2.,0.])
    def test_neutralisation_only_scales_nonservice(self):
        self.assertEqual(scaled_loss(23.,3.,.55),14.)
        self.assertEqual(scaled_loss(23.,3.,.75),18.)
        self.assertGreater(scaled_loss(23.,3.,1.),17.)
        self.assertLess(scaled_loss(23.,3.,.55),17.)
    def test_no_double_count(self):
        self.assertEqual(scaled_loss(23.,3.,1.),23.)
        self.assertEqual(scaled_loss(23.,0.,1.),23.)
    def test_crossover_drying_and_standing_water(self):
        self.assertEqual(surface_penalty("SOFT","MEDIUM"),0)
        self.assertGreater(surface_penalty("INTERMEDIATE","MEDIUM"),0)
        self.assertGreater(surface_penalty("INTERMEDIATE","WET"),0)
        cases=crossovers(self.s,self.m,self.w)
        self.assertEqual({v["compound"] for v in cases},{"WET","MEDIUM"})
    def test_revealed_weather_not_used_early(self):
        s=fixture(end=15,offset=0.)
        p,z=controlled(s,adv=0.,loss=5.)
        def sim(c):
            car,_,events,err=race(s,p,z,0,"Independent pace","Adaptive",{},conditions=c)
            self.assertIsNone(err)
            return car,events
        dry,ev=sim("Drying track")
        current,base=sim("Origin conditions")
        self.assertEqual(ev[:4],base[:4])
        self.assertEqual(current.compound,"INTERMEDIATE")
        self.assertEqual(dry.compound,"MEDIUM")
        self.assertEqual(sim("Standing water")[0].compound,"WET")
    def test_emergency_requires_explicit_scenario(self):
        p,z=controlled(self.x,adv=0.,loss=25.)
        def calls(c):return race(self.x,p,z,0,"Independent pace","Adaptive",{},conditions=c)[0].stops
        self.assertFalse(calls("Origin conditions"))
        self.assertEqual(calls("Emergency tyre change")[0][0],6)
    def test_identical_worlds_do_not_identify_preference(self):
        a=np.full(32,90.)
        self.assertEqual(margin_guard(a,a,1.,[]),"STRATEGIES INDETERMINATE")
        self.assertEqual(margin_guard(a,a+10,1.,["unknown"]),"STRATEGIES INDETERMINATE")
        self.assertEqual(margin_guard(a,a+10,1.,[]),"PIT NOW")
    def test_circuit_specific_position_guard(self):
        s=fixture(end=10,offset=0.)
        p,z=controlled(s,adv=5.,loss=1.)
        self.assertTrue(race(s,p,z,0,"Independent pace","Adaptive",{})[0].stops)
        s["session"]="2025-08-R"
        self.assertFalse(race(s,p,z,0,"Independent pace","Adaptive",{})[0].stops)
    def test_incomplete_set_history(self):
        self.assertIn("three",unsupported(dict(session="2025-08-R",trace_complete=False)))
    def test_pit_closed_overrides_scenario(self):
        self.assertIn("restriction",unsupported(dict(lane="CLOSED")))
        self.assertEqual(control_card(dict(self.s,lane="CLOSED",track="VSC"),dict(model=self.m))["status"],"UNAVAILABLE")
    def test_current_sc_is_stress_not_current_green_model(self):
        card=control_card(dict(self.s,track="SAFETY CAR"),dict(model=self.m))
        self.assertEqual(card["status"],"STRESS ONLY")
        self.assertEqual(card["reference"],5)
    def test_peer_leakage_rejected(self):
        with self.assertRaisesRegex(ValueError,"Future peer"):
            list(peer_paths(self.s,[dict(stamp=self.s["stamp"]+1)],32))
    def test_extrapolation_sensitivity(self):
        self.assertEqual(age_stress(5,4,9,3,1),0.)
        self.assertGreater(age_stress(5,7,9,3,1),age_stress(5,5,9,3,1))
    def test_common_endpoint_and_full_finish_never_mixed(self):
        from types import SimpleNamespace
        def clock(lap,seconds):
            return SimpleNamespace(lap=lap,stamp=seconds,crossings={9:seconds-(lap-9)*90,lap:seconds},
                stops=[],beyond_exposure=False)
        def arm(snapshot,prepared,shared,world,policy,first,cache,**kw):
            late=first=="Wait one"
            car=clock(9,870.) if late and world==0 else clock(10,950.+(4 if late else 0))
            return car,{},[],None
        with patch("grid.race",side_effect=arm):
            x=compare(self.x,fixed={7:"HARD"})
            self.assertEqual((x["endpoint"],x["paired"],x["full_distance"]),(9,32,31))
            self.assertAlmostEqual(x["mean"],-(31*4+10)/32)
            self.assertEqual(x["full_summary"]["mean"],-4.)
            self.assertEqual(compare(self.x,fixed={9:"HARD"})["paired"],0)
    def test_rival_response_can_remove_undercut(self):
        q=dict(driver="1",code="VER",teammate=False,forecast=self.x["cars"]["1"]["model"],
               gap=-1.,lap=5,feasible_laps=[6,7],window=[[6,7]])
        path=np.tile([89.,179.,269.,359.,449.],(192,1))
        with patch("intervention.draws",return_value=self.w):
            rows=rival_trials(self.s,self.m,self.w,[(q,path)],"INTERMEDIATE",self.i)
        by={(r["response"],r["our_entry"]):r for r in rows}
        self.assertEqual(by["Covers",6]["ahead"],1.)
        self.assertEqual(by["Pits first",6]["ahead"],0.)
        self.assertEqual(by["Pits first",7]["purpose"],"Overcut")
    def test_monza_origin_mutation(self):
        a=Archive("2025-16-R");b=copy.deepcopy(a)
        with tempfile.TemporaryDirectory() as folder:
            x=AdaptiveSession(a,"4",folder);y=AdaptiveSession(b,"4",folder)
            try:
                x.clock.advance(float("inf"),x.consume,lambda _:x.grid_origin is not None)
                now=x.clock.now
                for t,batch in b._groups:
                    if t<=now:continue
                    for k,v in batch:
                        if k=="lap":v[0].update(lap_time_s=900.,compound="WET",is_inlap=True)
                        if k=="weather_data":v["Rainfall"]=True
                        if k=="track_status":v["Status"]="5"
                        if k=="race_control_messages":v["Message"]="PIT ENTRY CLOSED"
                y.clock.advance(now,y.consume)
                self.assertIn("pit_intel",x.record)
                self.assertEqual(x.journal.prev,y.journal.prev)
                self.assertEqual(x.grid_origin,y.grid_origin)
            finally:
                x.journal.con.close();y.journal.con.close()
