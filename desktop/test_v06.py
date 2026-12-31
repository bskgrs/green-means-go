"""Independent closed-form and enumerated counterexamples for Desktop 0.6."""
import copy
import itertools
import tempfile
import unittest
import numpy as np

from adaptive import context,model,draws,COMPOUNDS,schedule
from strategy import DEFAULT
from live import AdaptiveSession
from timing import Archive,pit_access
from tyres import learn,curve
from policy import rollout,environment
from grid import prepare,race,compare
from frontier import build
from test_pit_grid import crew,fixture


def field(slope):
    return [dict(driver=str(d),stamp=600.,lap=6,compound='HARD',rain=False,temperature=20.,
                 track='GREEN',history=[[i,i,80+d+i*slope] for i in range(1,7)],
                 age=6,distance=18,remaining=12,session='synthetic',stint=2,compounds=['MEDIUM','HARD'],
                 pit_samples=[],roster_size=4,visits=[dict(lap=2)],lane='OPEN',crew=crew(str(d)))
            for d in range(4,8)]


def trial(distance=12,age=1,cap=90,slope=1.,loss=10.,used=None,stock=None,monaco=False):
    s,*peers=field(0)
    s.update(distance=6+distance,remaining=distance,age=age,compounds=used or s['compounds'])
    if monaco:s.update(session='2025-08-R',trace_complete=True,stints=[dict(stint=1)])
    p=dict(DEFAULT,maxage=cap,finish=True,loss=loss,service_mode='Fixed total',
           tolerance=0.,stock=stock if stock is not None else {'HARD':3})
    m=model(s,dict(context(s,peers),rubber=learn(s,peers)),p)
    m['stint']=2
    w=draws(m)
    w['common'].fill(90.)
    w['old'][:]=slope*(age+np.arange(distance))
    for i,c in enumerate(COMPOUNDS):
        w['fresh'][c][:]=slope*np.arange(distance)
    r=dict(origin=s,model=m,diagnostics={},peers=[],interaction=dict(action='Rival stays out',delay=1.,train=2.))
    r['strategy']=build(r,w,[])
    return r,w


class Corrections(unittest.TestCase):
    def test_A_common_wear(self):
        s,*peers=field(.4)
        f=learn(s,peers)
        m=model(s,dict(context(s,peers),rubber=f),dict(DEFAULT,finish=True))
        self.assertAlmostEqual(f['HARD']['early'][0],.4)
        self.assertAlmostEqual(m['shared'],0.)
        self.assertAlmostEqual(m['p']['advantage'],2.)
        self.assertAlmostEqual(curve(f['HARD'],12)[0],4.4)
        self.assertGreater(curve(f['HARD'],12)[1],curve(f['HARD'],6)[1])

    def test_B_fuel_only(self):
        s,*peers=field(-.2)
        self.assertAlmostEqual(learn(s,peers,fuel=-.2)['HARD']['late'][0],0.)
        m=model(s,dict(context(s,peers),rubber=learn(s,peers)),DEFAULT)
        self.assertAlmostEqual(m['shared'],-.2)
        self.assertEqual(m['p']['advantage'],0.)
        np.testing.assert_allclose(draws(m)['old'],0.)

    def test_C_only_multiple_stops_feasible(self):
        # At most 3+4 laps reachable with one stop.
        r,w=trial(distance=11,cap=4,stock={'HARD':2})
        self.assertEqual(r['command']['stops'],[[9,'HARD'],[13,'HARD']])
        self.assertFalse(trial(distance=11,cap=4,stock={'HARD':1})[0]['strategy'])
        self.assertEqual(len(trial(distance=15,cap=4)[0]['command']['stops']),3)

    def test_D_two_beats_one_by_exhaustive_integer_sum(self):
        # Partition 18 total tyre laps, including one already completed.
        # Total excess for 1/2/3 stops = 72+15,45+30,32+45.
        # Use an independent exhaustive check at a price separating two and three.
        r,w=trial(distance=17,loss=15.)
        mins=[]
        for visits in range(4):
            totals=[]
            for ks in itertools.combinations(range(1,17),visits):
                age=1
                total=0
                for lap in range(1,18):
                    total+=age
                    age+=1
                    if lap in ks:total+=15;age=0
                totals.append(total)
            mins.append(min(totals))
            actual=min(x['mean'] for x in r['strategy']['rows'] if x['count']==visits)
            self.assertAlmostEqual(actual,17*90+mins[-1])
        self.assertEqual(mins,[153,87,75,77])
        self.assertEqual(r['command']['stops'],[[11,'HARD'],[17,'HARD']])

    def test_E_no_reset_value(self):
        r,_=trial(slope=0)
        self.assertEqual(r['recommendation'],'FINISH ON CURRENT SET')
        self.assertAlmostEqual(r['strategy']['choice']['paired']['delta'],-10.)
        self.assertIn('1 confirmed stops',r['reason'])
        self.assertIn('1 → 13',r['reason'])

    def test_F_dry_and_monaco(self):
        r,_=trial(distance=2,slope=0,used=['HARD'],stock={'MEDIUM':1})
        self.assertEqual(r['command']['action'],'MANDATORY PIT')
        self.assertEqual(r['command']['stops'],[[7,'MEDIUM']])
        self.assertEqual(len(trial(slope=0,monaco=True)[0]['command']['stops']),2)
        self.assertFalse(trial(used=['HARD'])[0]['strategy'])

    def test_G_pit_state(self):
        rows=[dict(Time=i,Message='PIT '+s) for i,s in enumerate(
            ['LANE OPEN','LANE CLOSED','LANE OPENED','ENTRY CLOSED','LANE OPEN','EXIT CLOSED','ENTRY OPEN','EXIT OPENED'])]
        self.assertEqual([pit_access(rows[::-1],0,k) for k in range(8)],
                         ['OPEN','CLOSED','OPEN','CLOSED','CLOSED','CLOSED','CLOSED','OPEN'])
        self.assertEqual(pit_access([rows[0],dict(Time=1,Message='PIT LANE ENTRY CLOSED')],0,2),'CLOSED')
        self.assertEqual(pit_access([rows[0],rows[5],dict(Time=6,Message='GREEN LIGHT - PIT EXIT OPEN')],0,6),'OPEN')
        self.assertEqual(pit_access([],0,10),'UNKNOWN')
        self.assertEqual(pit_access(rows,None,8),'UNKNOWN')
        self.assertEqual(pit_access(rows,1,0),'UNKNOWN')

    def test_H_commit_and_both_simulators(self):
        r,w=trial(distance=7,age=3,cap=4,used=['HARD'],stock={'MEDIUM':1,'HARD':1})
        m=r['model']
        self.assertEqual(r['recommendation'],m['command']['action'])
        self.assertEqual(m['command']['stops'],r['strategy']['choice']['stops'])
        expected=m['command']['stops']
        self.assertEqual(expected[0][0],7)
        _,events,_=rollout(m,[],r['interaction'],environment(m),w=w)
        self.assertEqual([[v['lap'],v['executed']] for v in events if v['executed']],expected)
        self.assertEqual(events[1]['age'],1)
        snap=fixture(end=13)
        snap['cars']['4'].update(model=m,lap=6,stint=2)
        snap['cars'].pop('1')
        prep,z=prepare(snap,32,'Fixed total',2.5)
        car,_,_,err=race(snap,prep,z,0,'Independent pace','Adaptive',{})
        self.assertIsNone(err)
        self.assertEqual([[a,b] for a,b,*_ in car.stops],expected)
        self.assertEqual(car.stint,2+len(expected))

    def test_I_paired_worlds(self):
        r,w=trial(slope=0)
        w['common']+=np.arange(192)[:,None]
        w['loss3'][:]=17
        base=schedule(r['model'],w,[])
        other=schedule(r['model'],w,[(7,'HARD'),(9,'HARD'),(11,'HARD')])
        np.testing.assert_allclose((other-base).sum(1),37)
        result=compare(fixture(),challenger='Wait one')
        self.assertEqual(result['identical_paths'],32)
        self.assertEqual(result['distinct_paths'],0)
        self.assertEqual(result['call'],'INDETERMINATE')

    def test_J_unreleased_mutation(self):
        a=Archive('2025-03-R')
        b=copy.deepcopy(a)
        with tempfile.TemporaryDirectory() as root:
            x,y=[AdaptiveSession(q,'1',root) for q in (a,b)]
            try:
                x.clock.advance(float('inf'),x.consume,lambda _:bool(x.branch))
                for t,batch in b._groups:
                    if t<=x.clock.now:continue
                    for k,v in batch:
                        if k=='lap':v[0].update(lap_time_s=450.,tyre_life_laps=900)
                        if k=='race_control_messages':v['Message']='PIT LANE CLOSED'
                y.clock.advance(x.clock.now,y.consume)
                self.assertEqual(x.record['command'],y.record['command'])
                self.assertEqual(x.journal.prev,y.journal.prev)
            finally:
                x.journal.con.close()
                y.journal.con.close()


    def test_common_wear_can_repay_service(self):
        s,*others=field(.4)
        s.update(distance=30,remaining=24)
        p=dict(DEFAULT,service_mode='Fixed total',loss=12.,stock={'HARD':3},finish=True)
        m=model(s,dict(context(s,others),rubber=learn(s,others)),p)
        w=draws(m)
        r=dict(origin=s,model=m,diagnostics={},peers=[],interaction=dict(action='Rival stays out',delay=1.,train=2.))
        chosen=build(r,w,[])['choice']
        self.assertGreater(chosen['count'],0)
        self.assertLess(chosen['mean'],(w['common']+w['old']).sum(1).mean())

    def test_past_stint_deduplication_and_deletion(self):
        s,*others=field(.4)
        profile=learn(s,others,prior=others,deleted={('4',3)},trains={('5',4):True,('5',5):False})
        self.assertEqual(profile['HARD']['changes'],17)
        self.assertAlmostEqual(profile['HARD']['late'][0],.4)

    def test_stock_identity_and_full_schedule_price(self):
        r,w=trial(distance=15,cap=4,stock={'HARD':1,'MEDIUM':1,'SOFT':1})
        stops=r['command']['stops']
        self.assertEqual(sorted(c for _,c in stops),['HARD','MEDIUM','SOFT'])
        self.assertEqual([t for t,_ in stops],[9,13,17])
        self.assertAlmostEqual(schedule(r['model'],w,stops).sum(1).mean(),r['strategy']['choice']['mean'])
        with self.assertRaises(ValueError):trial(stock={'MEDIUM':-1})

    def test_wait_reprices_using_only_first_innovation(self):
        from execution import next_plan
        m={'origin':5,'p':{'rho':.5},'continuations':[
            dict(stops=[[7,'HARD']],time=501,k=2),dict(stops=[],time=500,k=5)]}
        self.assertEqual(next_plan(m,[],5,0,'Wait one',10),[])
        self.assertEqual(next_plan(m,[],6,0,'Wait one',10),[[7,'HARD']])
        self.assertEqual(next_plan(m,[],6,0,'Wait one',-10),[])

    def test_grid_distinct_count_and_replay(self):
        r,w=trial(distance=9,slope=0)
        snap=fixture(end=15)
        snap['cars']['4'].update(model=r['model'],lap=6)
        a=compare(snap,challenger='Other stops')
        self.assertGreater(a['distinct_paths'],0)
        self.assertEqual(a['identical_paths'],0)
        self.assertEqual(a,compare(copy.deepcopy(snap),challenger='Other stops'))


    def test_synthetic_future_mutation(self):
        s,*peers=field(.4)
        future=dict(peers[0],driver='88',stamp=s['stamp']+1)
        early=learn(s,peers,[future])
        future.update(history=[[i,i,500*i] for i in range(1,7)])
        self.assertEqual(early,learn(s,peers,[future]))
        r,w=trial(distance=11,cap=4)
        m=r['model']
        env=environment(m)
        baseline=rollout(m,[],r['interaction'],env,w=w)[1]
        env['delay'][5:]=65.
        changed=rollout(m,[],r['interaction'],env,w=w)[1]
        self.assertEqual(baseline[:5],changed[:5])
        self.assertNotEqual(baseline[-1]['elapsed'],changed[-1]['elapsed'])
