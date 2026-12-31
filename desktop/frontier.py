"""Authoritative managed-car action. Score only distinct complete feasible schedules."""
import numpy as np
from strategy import segments
from adaptive import draws
from planner import schedules,price,compliant
from intervention import peer_paths,opportunity,rival_trials,crossovers,scaled_loss

def lap_payback(savings,charge):
    hit=np.flatnonzero(np.cumsum(savings)>=charge)
    return int(hit[0]+1) if len(hit) else None

def rank_options(pool):
    mean=min(pool,key=lambda x:x['mean'])
    risk=min(pool,key=lambda x:x['cvar'])
    protect=min(pool,key=lambda x:(x['entry'] is not None,x['lost'] if x['lost'] is not None else 2,x['mean']))
    floors=[min(x['stress'][j] for x in pool) for j in range(len(mean['stress']))]
    for x in pool:x['regret']=max(y-z for y,z in zip(x['stress'],floors))
    return mean,risk,protect,min(pool,key=lambda x:x['regret'])

def policy(pool,tol,flags,n,threat=None,transition=False):
    if not pool:return None,'INSUFFICIENT EVIDENCE',['no legal continuation']
    mean,risk,protect,robust=rank_options(pool)
    wait=min((v for v in pool if v['entry']!=n+1),key=lambda x:x['mean'],default=None)
    if wait is None:return mean,'MANDATORY PIT',['no legal delay']
    reasons=[]
    if mean!=robust:reasons.append('stress ranking differs')
    if mean!=risk:reasons.append('downside tradeoff')
    if mean['entry']==n+1:
        if mean['mean']+tol+1.96*mean['se']>=wait['mean']:
            return wait,'WAIT ONE LAP',['inside margin, reassess']
        if flags:reasons.append('conditional immediate entry')
        return mean,'PIT NOW',reasons
    if transition:return mean,'PREPARE COMPOUND CHANGE',reasons
    if not mean['entry']:return mean,'FINISH ON CURRENT SET',reasons
    if mean['entry']==n+2:return mean,'WAIT ONE LAP',reasons
    return mean,'TARGET PIT WINDOW' if mean is robust else 'EXTEND STINT',reasons

def build(r,w,paths):
    s,m=r['origin'],r['model']
    p=m['p']
    n,R=s['lap'],s['remaining']
    N=len(w['loss'])
    plans=price(s,m,w,paths,r['interaction'],schedules(s,m,w,paths,r['interaction']))
    if not plans:return None
    pool=[x for x,_ in plans if x['screen']]
    if not pool:return None
    wait=[x for x in pool if x['k']>1]
    fastest=lambda group:min(group,key=lambda z:z['mean'],default=None)
    ref=fastest(wait or pool)
    vec={x['label']:cost for x,cost in plans}
    refvec=vec[ref['label']]
    for x,cost in plans:
        d=cost-refvec
        x.update(delta=float(d.mean()),p90=float(np.quantile(d,.9)),se=float(d.std(ddof=1)/np.sqrt(N)),
                 cvar=float(np.sort(d)[-int(np.ceil(N*.10)):].mean()),quantiles=np.quantile(cost,[.1,.5,.9]).tolist())
    flags=[]
    if len(paths)+1<s['roster_size']:flags.append('partial field')
    if s.get('lane')!='OPEN':flags.append('access unconfirmed')
    if 'stock' not in p:flags.append('spares assumed')
    if not m['shared_known']:flags.append('shared drift unresolved')
    if s['session']=='2025-08-R':flags.append('3-set proxy')
    surface=m['ctx'].get('surface',{})
    transition=bool(surface.get('transitions') and (s['compound'] in ('WET','INTERMEDIATE'))!=s['rain'])
    choice,action,more=policy(pool,p['tolerance'],flags,n,transition=transition)
    mean,risk,protect,robust=rank_options(pool)
    flags+=more
    if choice['extra']:flags.append('age extrapolation')
    if choice['support']=='scenario':flags.append('compound scenario')
    flags.append('fuel / wear allocation assumed')
    by_time={}
    for x in sorted(pool,key=lambda z:z['mean']):
        by_time.setdefault(x['k'],x)
    window=segments(sorted({x['entry'] for x in pool if x['entry'] and choice['entry'] and
        (x['compound'],x['count'])==(choice['compound'],choice['count']) and x['mean']<=choice['mean']+p['tolerance']}))
    def paired(alt):
        if not alt:return None
        diff=vec[choice['label']]-vec[alt['label']]
        return dict(other=alt['label'],stops=alt['stops'],rank=alt['position'],loss_exposure=alt['lost'],downside=alt['cvar'],delta=float(diff.mean()),p10=float(np.quantile(diff,.1)),
                    p90=float(np.quantile(diff,.9)),se=float(diff.std(ddof=1)/np.sqrt(N)),other_mean=alt['mean'])
    choice['paired']=paired(fastest(x for x in pool if x!=choice))
    choice['comparisons']={name:paired(fastest(x for x in pool if x!=choice and test(x))) for name,test in (
        ('immediate',lambda x:x['k']==1),('delay',lambda x:x['k']>1),('extend',lambda x:2<x['k']<R),
        ('compound',lambda x:x['entry'] and x['compound']!=choice['compound']),
        ('count',lambda x:x['count']!=choice['count']))}
    choice['opportunity_cost']=choice['mean']-mean['mean']
    for x in pool:x['opportunity_cost']=x['mean']-mean['mean']
    stops=choice['stops']
    reason=choice['label']+' · '+str(len(stops))+' additional'
    if not stops:
        wear=w['old'][:,-1]
        comp=choice['paired']
        reason=(f"{len(s['visits'])} confirmed stops · age {s['age']:g} → {s['age']+R:g} · {choice['regulatory']}. "
                f"Final pace loss {wear.mean():+.2f} s (P10–90 {np.quantile(wear,.1):+.2f} to {np.quantile(wear,.9):+.2f}). "+
                (f"Best stop costs {-comp['delta']:+.2f} s net." if comp else "No feasible additional stop."))
    command=dict(action=action,stops=stops,origin=n,conditions=flags,window=window,
                 compound=choice['compound'] if stops else None)
    m['command']=command
    m['alternatives']={name:val['stops'] for name,val in choice['comparisons'].items() if val}
    # Only origin-feasible plans are available for the one-lap recourse arm.
    m['continuations']=[dict(stops=x['stops'],time=x['mean'],k=x['k']) for x in by_time.values()]
    rows=[]
    for k,x in sorted(by_time.items()):
        d=vec[x['label']]-refvec
        rows.append(dict(k=k,lap=x['entry'],label=x['label'],mean=x['mean'],quantiles=x['quantiles'],stops=x['stops'],
                         delta=x['delta'],mcse=x['se'],prob=float((d<0).mean()),regret=x['mean']-mean['mean'],
                         rejoin=dict(traffic=x['traffic'],queue=x['queue'])))
    r.update(rows=rows,window=window,command=command,best=choice['k'],recommendation=action,
             reason=reason+' Conditional · '+', '.join(flags))
    c=choice['compound']
    r['diagnostics']['newcompound']=c
    alt={}
    for x in sorted(pool,key=lambda x:x['mean']):
        if x['entry']:alt.setdefault(x['compound'],x)
    r['compounds']={c:dict(lap=x['entry'],mean=x['mean'],quantiles=x['quantiles'],basis=m['offsets'][c]) for c,x in alt.items()}
    two=fastest(x for x in pool if x['count']==2)
    if two:r['two_stop']=dict(stops=two['stops'],quantiles=two['quantiles'])
    mate=next((q for q,_ in paths if q['teammate']),None)
    pairs=s['pit_samples']
    def med(key):return float(np.median([x[key] for x in pairs])) if pairs else None
    short=compliant(s,p,(c,)) and not p.get('stock')
    rivals=rival_trials(s,m,w,list(peer_paths(s,r['peers'],N)),c,r['interaction']) if short else []
    weather=crossovers(s,m,w) if short else []
    hot=[z for z in weather if transition and z['vs_no_stop'] is not None and z['vs_no_stop']>0]
    r['pit_intel']=dict(limits=flags,rule=opportunity(s),field=len(paths)+1,worlds=N,
        access=s.get('lane'),rival=rivals,weather=weather,
        phases=dict(pairs=len(pairs),lane=med('lane'),outlap=med('outlap_excess'),entry=med('inlap_excess'),warmup='EMBEDDED'),
        stress_entry=min(pool,key=lambda x:x['stress'][1])['entry'],local=m['local'],shared=m['shared'] if m['shared_known'] else None,
        teammate=mate['code'] if mate else None,team_window=mate['window'] if mate else [],
        stress={name:float(scaled_loss(w['loss'],w['service'],f).mean()) for name,f in [('Green',1.),('SC',.55),('VSC',.75)]})
    return dict(rows=[z for z,_ in plans],reference=ref['label'],choice=choice,mean=mean['label'],risk=risk['label'],
        robust=robust['label'],protect=protect['label'],quality='CONDITIONAL',flags=flags,
        threat=any(x['window_in_laps'] in (1,2) for x in rivals),
        tactics=sorted({x['purpose'] for x in rivals if x['mean_gap']>0}),crossover=hot,surface=surface,front=alt,can_wait=bool(wait))
