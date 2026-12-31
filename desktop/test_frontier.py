"""Controlled development tests for v0.5."""
import unittest
from copy import deepcopy
import tempfile
import numpy as np
from tyres import learn,weather,curve,template
from adaptive import context,model,draws,schedule
from strategy import DEFAULT,alternatives
from frontier import lap_payback,policy,rank_options
from intervention import crossovers
from test_adaptive import origin
from grid import follow
from timing import Archive
from live import AdaptiveSession

def field():
    return [dict(origin(),driver=str(j),compound='HARD' if j<3 else 'MEDIUM',
        history=[[a,a,89+j+.2*a+(0 if j<3 else .4*a+max(a-3,0)*.4)] for a in range(1,7)],lap=6) for j in range(5)]

def option(lap,cost,lost,stress):
    return dict(entry=lap,mean=cost,lost=lost,stress=[cost,stress],cvar=cost-100,
        p90=cost-100,se=.01,delta=cost-100,support='observed',extra=0)

class TyreCases(unittest.TestCase):
    def test_shared_change(self):
        s,*p=field()
        f=learn(s,p)
        self.assertAlmostEqual(f['HARD']['early'][0],.2)
        self.assertFalse(f['MEDIUM']['hinge'])
        # Two drivers trigger pooled slopes. The five changes include three at +1.0.
        self.assertAlmostEqual(f['MEDIUM']['early'][0],1.)
    def test_incompatible_context(self):
        s,*p=field()
        self.assertNotIn('MEDIUM',learn(s,[dict(x,rain=True) if x['compound']=='MEDIUM' else x for x in p]))
    def test_future_driver(self):
        s,*p=field()
        self.assertNotIn('MEDIUM',learn(s,[dict(x,stamp=501) if x['compound']=='MEDIUM' else x for x in p]))
    def test_intercept_invariance(self):
        s,*p=field()
        initial=learn(s,p)
        for row in p[-1]['history']:row[2]+=15
        self.assertAlmostEqual(learn(s,p)['MEDIUM']['early'][0],initial['MEDIUM']['early'][0])
    def test_hinge(self):
        p=field();p.extend([dict(p[j],driver=str(j+5)) for j in (0,1,3)])
        f=learn(p[0],p[1:])['MEDIUM']
        self.assertTrue(f['hinge'])
        self.assertGreater(f['late'][0],f['early'][0])
    def test_extrapolation(self):
        f=dict(lo=2,hi=8,pivot=4,early=[-.3,.1],late=[.2,.3])
        np.testing.assert_allclose(curve(f,[2,4,5,8,60])[0],[0,0,.2,.8,11.2])
        self.assertGreater(curve(f,8)[1],curve(f,4)[1])
    def test_no_transplanted_bonus(self):
        m=dict(rubber={'HARD':dict(lo=1,hi=7,pivot=4,early=[1,0],late=[1,0])},age=6,compound='HARD',offsets={'MEDIUM':[0],'HARD':[0]})
        self.assertEqual(template(m,'MEDIUM',1)[0],0)
        self.assertEqual(template(m,'HARD',1)[0],-5)
    def test_exact_exposure_integral(self):
        from tyres import duration_stress
        from intervention import age_stress
        m=dict(sd=1.2,rubber={'HARD':dict(hi=10)},span=3)
        for age in (0,8,12):
            self.assertAlmostEqual(duration_stress(m,'HARD',age,15),age_stress(age,15,10,3,1.2))
    def test_mandatory_regret_excludes_illegal_actions(self):
        from tyres import regret
        self.assertEqual(regret(np.array([1.,2.,3.,np.inf]),np.array([9.,4.,1.,0.])).argmin(),1)
    def test_unsupported_regret(self):
        from tyres import regret
        self.assertTrue(np.isinf(regret(np.array([np.inf]),np.array([1.]))).all())
    def test_dynamic_obligation(self):
        from policy import rollout,environment
        s=dict(origin(),compound='MEDIUM',compounds=['MEDIUM'],age=5,session='synthetic',age_exposure={'MEDIUM':5,'HARD':5})
        m=model(s,dict(context(s,[]),rubber={}),dict(DEFAULT,finish=True))
        m.update(first_compound='HARD',first_action='STAY OUT',sd=1.)
        w=draws(m);_,events,_=rollout(m,[],{'action':'Rival stays out'},environment(m),w=w)
        self.assertFalse(events[0]['executed'])
        self.assertTrue(any(x['executed']=='HARD' for x in events))
        turn=next(i for i,x in enumerate(events) if x['executed'])
        self.assertEqual(events[turn+1]['age'],1)
    def test_weather_cutoff(self):
        w=[dict(Time=1,Rainfall=True),dict(Time=2,Rainfall=False),dict(Time=3,Rainfall=True)]
        self.assertEqual(weather(w,2),weather(w[:2],2))
        self.assertEqual(weather(w,2)['transitions'],1)
    def test_pit_break_even(self):
        self.assertIsNone(lap_payback([.2]*20,24))
        self.assertEqual(lap_payback([3]*20,24),8)
    def test_drying(self):
        s=dict(origin(),remaining=20,distance=25);m=model(s,context(s,[]),dict(DEFAULT,finish=True))
        w=draws(m);w['loss'].fill(16);w['old'].fill(0);w['gain'].fill(0);w['age'].fill(0)
        for a in w['shifts'].values():a.fill(0)
        r=next(x for x in crossovers(s,m,w) if x['path']=='Drying track')
        self.assertEqual(r['compound'],'MEDIUM')
        self.assertEqual(r['entry'],7);self.assertEqual(r['payback'],11)
        self.assertLess(r['reversal'],0);self.assertGreater(r['vs_no_stop'],0)
    def test_no_invented_overtake(self):
        self.assertGreaterEqual(follow(80,90,.3,'2025-16-R'),89.7)
        self.assertEqual(follow(80,90,.3,'2025-08-R'),90)
    def test_negligible_gain(self):
        a,b=option(11,99.9,1,99),option(None,100,None,100)
        self.assertTrue(policy([a,b],1,[],10,None,False)[1]=='WAIT ONE LAP')
    def test_structural_limit(self):
        a,b=option(11,80,0,80),option(None,100,None,100)
        self.assertEqual(policy([a,b],1,[],10,None,False)[1],'PIT NOW')
        for a['se'] in (.1,.00001):
            self.assertIn('conditional immediate entry',policy([a,b],1,['missing rival'],10,None,False)[2])
    def test_robust_regret(self):
        a,b=option(11,95,1,120),option(None,100,None,100)
        self.assertEqual(rank_options([a,b]),(a,a,b,b))
    def test_inventory(self):
        s=origin()
        self.assertEqual(alternatives(s,dict(DEFAULT,finish=True,inventory=False),'HARD'),[9])
        self.assertEqual(alternatives(dict(s,compounds=['HARD']),dict(DEFAULT,finish=True,inventory=False),'HARD'),[])
    def test_actual_origin_only(self):
        with tempfile.TemporaryDirectory() as folder:
            a=AdaptiveSession(Archive("2025-13-R"),'4',folder)
            try:
                a.clock.advance(float("inf"),a.consume,lambda _:a.record and a.record['origin']['lap']==10)
                rec=a.record;f=rec['strategy']
                self.assertLessEqual(f['surface']['end'],rec['origin']['stamp'])
                self.assertTrue(any(x['entry'] is None for x in f['rows']))
                self.assertTrue(any(x['compound']=='MEDIUM' and x['entry']==11 for x in f['rows']))
                self.assertTrue(all(x['k']>0 for x in f['rows']))
                self.assertIn(f['choice'],f['rows'])
                self.assertTrue(f['choice']['screen'])
                self.assertEqual(f,a.preview(a.params,a.interaction)['strategy'])
                self.assertTrue(all(q['stamp']<=rec['origin']['stamp'] for q in rec['peers']))
            finally:a.journal.con.close()
