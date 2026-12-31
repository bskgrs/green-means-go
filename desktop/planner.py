"""Origin-bound search. Lap k is an in-lap on the old set. All stops need an out-lap."""
from itertools import product
from collections import Counter
import numpy as np
from strategy import DRY,legal
from adaptive import COMPOUNDS,tyre_path
from intervention import queue_delay,surface_penalty


def visit(w,j):
    key=str(j+1) if j else ''
    return w.get('loss'+key,w['loss']),w.get('service'+key,np.zeros_like(w['loss']))


def catalogue(s,p):
    if s.get('lane')=='CLOSED' or not p['inventory']:return ()
    request=p['newcompound']
    allowed=DRY if s['compound'] in DRY else {'INTERMEDIATE','WET'} if s.get('rain') else {s['compound'],*DRY}
    if request!='AUTO':allowed={request}
    elif s['compound'] not in DRY:allowed|=DRY
    if 'stock' in p and any(c not in COMPOUNDS or type(n)!=int or n<0 for c,n in p['stock'].items()):
        raise ValueError('Invalid available fresh-set counts')
    return tuple(c for c in COMPOUNDS if c in allowed and p.get('stock',{}).get(c,0 if 'stock' in p else 3)>0)


def compliant(s,p,sets):
    if not sets and not p['finish']:return False
    if s.get('session')=='2025-08-R':
        if not s.get('trace_complete') or len({a['stint'] for a in s['stints']})+len(sets)<3:return False
    if 'stock' in p and any(cnt>p['stock'].get(c,0) for c,cnt in Counter(sets).items()):return False
    return legal([*s['compounds'],*sets])


def schedules(s,m,w,paths,interaction):
    """Backward shortest paths for each compound order, conditional on first entry.
    Additive queue/traffic screen uses projected clocks. Reprice retained paths
    on their actual cumulative clocks before choosing. No global nonlinear guarantee.
    """
    p=m['p']
    R=s['remaining']
    age=s['age']
    cap=min(25,p['maxage']) if s.get('session')=='2025-23-R' else p['maxage']
    if age+R<=cap and compliant(s,p,()):yield ()
    kinds=catalogue(s,p)
    if not kinds or R<2 or age+1>cap:return
    k=np.arange(1,R)
    ids=np.arange(len(k))
    lens=k[None,:]-k[:,None]
    old=w['old'].mean(0).cumsum()
    post={c:np.r_[0.,tyre_path(w,c,R).mean(0).cumsum()] for c in kinds}
    # Proxy for the timing of a second or third stop before full path pricing.
    elapsed=w['common'].mean(0).cumsum()
    charges=[]
    earlier=0.
    for j in range(3):
        net,service=visit(w,j)
        loss=float(net.mean())
        charge=np.full(len(k),loss+p['traffic'])
        if paths:
            entry=elapsed[:-1]+earlier+(old[:-1] if not j else 0.)
            exit_time=entry+loss+np.diff(elapsed)
            caught=np.zeros(len(k),bool)
            for q,path in paths:
                clock=path.mean(0)
                gap=clock[1:]-exit_time
                caught|=(gap<0)&(gap>=-interaction['train'])
                if q['teammate']:
                    in_box=np.array([any(lo<=s['lap']+h<=hi for lo,hi in q['window']) for h in k])
                    charge+=in_box*queue_delay(clock[:-1]-entry,float(service.mean()))
            charge+=caught*interaction['delay']
        charges.append(charge)
        earlier+=loss
    for count in range(1,min(3,R-1)+1):
        # Retain the best additive continuation per first lap and first type.
        best={};routes={}
        for seq in product(kinds,repeat=count):
            if not compliant(s,p,seq):continue
            if p['newcompound']=='AUTO' and 'stock' not in p:
                # Unknown offsets are stress-only except to satisfy the dry rule.
                unknown=[c for c in seq if c!=s['compound'] and not m['offsets'][c][2].startswith('released')]
                if count>1 and unknown and (legal(s['compounds']) or len(unknown)>1 or legal([*s['compounds'],*(c for c in seq if c not in unknown)])):continue
            value=np.where(R-k<=cap,post[seq[-1]][R-k]+charges[count-1],np.inf)
            links=[]
            for j in reversed(range(count-1)):
                a=np.where((lens>0)&(lens<=cap),post[seq[j]][lens]+value[None,:],np.inf)
                link=a.argmin(1)
                links.append(link)
                value=charges[j]+a[ids,link]
            cost=np.where(age+k<=cap,value+old[:-1],np.inf)
            c=seq[0]
            if c not in best:best[c]=np.full(len(k),np.inf)
            improved=np.flatnonzero(cost<best[c])
            best[c][improved]=cost[improved]
            for i in improved:
                at=int(i)
                plan=[(at+1,c)]
                for step,new in zip(reversed(links),seq[1:]):
                    at=int(step[at])
                    plan.append((at+1,new))
                routes[c,int(i)]=tuple(plan)
        yield from routes.values()


def price(s,m,w,paths,interaction,plans,charges=None):
    """Same-world Monte Carlo, all visits. No extra out-lap or warm-up charge."""
    N,R=w['common'].shape
    prefix=lambda x:np.c_[np.zeros(N),x.cumsum(1)]
    clock=prefix(w['common'])
    current=prefix(w['old'])
    fresh={c:prefix(tyre_path(w,c,R)) for c in COMPOUNDS}
    pit=[visit(w,j) for j in range(3)]
    mate=next(((q,a) for q,a in paths if q['teammate']),None)
    if mate:
        from adaptive import draws
        service=draws(mate[0]['forecast'],N).get('service',np.zeros(N))
    n=s['lap']
    reference_rank=1+sum(q['gap']<0 for q,_ in paths)
    wear={}
    for c in COMPOUNDS:
        hi=(m.get('rubber') or {}).get(c,{}).get('hi',0)
        wear[c]=hi
    # Conditional race-control stress at the first entry. Green is the reference.
    result=[]
    for plan in plans:
        cost=np.zeros(N)
        previous=0
        c=s['compound']
        age=s['age']
        tyre=current
        queue=traffic=stress=blocked=response=0.
        extra=0
        pos=lost=catch=recovery=None
        trace=[]
        neutral=[0.,0.]
        rain=0.
        for j,(end,new) in enumerate((*plan,(R,None))):
            length=end-previous
            cost+=tyre[:,length]
            trace.append([c,age,age+length])
            excess=max(0,age+length-wear[c])
            extra+=min(length,excess)
            def squares(t):return t*(t+1)*(2*t+1)/6
            stress+=m['sd']*(squares(excess)-squares(max(0,age-wear[c])))/m['span']**2
            rain+=max(0,end-max(previous,R//2))*surface_penalty(c,'MEDIUM' if s['rain'] else 'INTERMEDIATE')
            if not new:break
            loss,stat=pit[j]
            arrival=clock[:,end]+cost
            before=cost.copy()
            if mate and any(lo<=n+end<=hi for lo,hi in mate[0]['window']):
                qd=queue_delay(mate[1][:,end-1]-arrival,service)
                queue+=float(qd.mean())
                cost+=qd
            cost+=loss
            if not j:
                move=float((loss-stat).mean())
                neutral=[-.45*move,-.25*move]
            tyre=fresh[new]
            if paths:
                ours=clock[:,end+1]+cost+tyre[:,1]
                gaps=np.stack([path[:,end]-ours for _,path in paths])
                near=(gaps<0)&(gaps>=-interaction['train'])
                caught=near.any(0)
                charge=caught*interaction['delay']
                traffic+=float(charge.mean())
                cost+=charge
                if j==0:
                    rank=1+(gaps<0).sum(0)
                    pos=np.quantile(rank,[.1,.5,.9],method='inverted_cdf').tolist()
                    lost=float((rank>reference_rank).mean())
                    catch=float(caught.mean())
                # Compare an early cover with a delayed rival on the same clocks.
                # A cover changes only the rival's clock and our incremental traffic.
                for idx,(q,path) in enumerate(paths):
                    if not q['teammate'] and n+end in q['feasible_laps']:
                        cover=gaps[idx]+q['pit'][1]
                        alt=(near.sum(0)-near[idx]>0)|((cover<0)&(cover>=-interaction['train']))
                        response+=float((alt.mean()-caught.mean())*interaction['delay'])
                        break
                until=min(plan[j+1][0] if j+1<len(plan) else R,end+4)
                if until>end+1:
                    after=clock[:,until]+cost+tyre[:,until-end]
                    later=np.stack([path[:,until-1]-after for _,path in paths])
                    blocked+=float(np.where(near,np.maximum(later,0),0).max(0).mean())
                    if not j:recovery=float(((later<0).sum(0)+1<rank).mean())
            cost+=m['p']['traffic']
            if not j:first_extra=float(np.mean(cost-before-loss))
            if charges is not None:charges[n+end]=cost-before-loss
            previous,c,age=end,new,0
        cost+=clock[:,-1]
        mean=float(cost.mean())
        k,c=plan[0] if plan else (R,s['compound'])
        stops=[[n+t,kind] for t,kind in plan]
        label=' + '.join(f'L{lap} {kind}' for lap,kind in stops) or 'Finish on current set'
        support=all(kind in (m.get('rubber') or {}) and (kind==s['compound'] or m['offsets'][kind][2].startswith('released')) for kind,_,_ in trace)
        row=dict(label=label,entry=n+k if plan else None,compound=c,k=k,stops=stops,ages=trace,
                 count=len(plan),two=stops[1][0] if len(plan)>1 else None,mean=mean,extra=int(extra),
                 position=pos,lost=lost,traffic=catch,queue=queue,recovery=recovery,blocked=blocked,cover=response,
                 traffic_seconds=traffic,stress_wear=stress,support='observed' if support else 'scenario',
                 regulatory='3 sets proxy' if s.get('session')=='2025-08-R' else '25 cap' if s.get('session')=='2025-23-R' else 'legal',
                 screen=True,stress=[mean,mean+stress,mean+blocked,mean+response,mean+rain,*[mean+x for x in neutral]])
        if plan and m['p']['newcompound']=='AUTO' and 'stock' not in m['p'] and legal(s['compounds']) and c!=s['compound'] and not m['offsets'][c][2].startswith('released'):
            row['screen']=False
        if plan:
            benefit=w['old'][:,k:]-np.diff(fresh[c],axis=1)[:,:R-k]
            row['gain']=float(benefit[:,0].mean())
            length=(plan[1][0] if len(plan)>1 else R)-k
            hit=np.flatnonzero(benefit.mean(0)[:length].cumsum()>=pit[0][0].mean()+first_extra)
            row['payback']=n+k+int(hit[0])+1 if len(hit) else None
        result.append((row,cost))
    return result
