"""Within-race, released crossing contrasts only. No archive or future signals."""
from collections import defaultdict
from statistics import median
import numpy as np

def weather(rows,stamp):
    w=[q for q in rows if q['Time']<=stamp and q.get('Rainfall') is not None][-6:]
    if not w:return {}
    def change(k):
        a=[x[k] for x in w if x.get(k) is not None]
        return a[-1]-a[0] if len(a)>1 else None
    return dict(samples=len(w),rain_share=sum(q['Rainfall'] for q in w)/len(w),
        track_change=change('TrackTemp'),air=w[-1].get('AirTemp'),humidity=w[-1].get('Humidity'),
        transitions=sum(a['Rainfall']!=b['Rainfall'] for a,b in zip(w,w[1:])),end=w[-1]['Time'])

def learn(s,peers,prior=(),fuel=0.,track=0.,deleted=frozenset(),trains=None):
    """Conditional decomposition. External fuel and track increments are scenario inputs.
    Zero common drift is the reference allocation of positive net changes.
    Negative changes persist as pace evolution, never as a reset penalty.
    """
    grouped=defaultdict(dict)
    for p in [*prior,*peers,s]:
        if p['stamp']>s['stamp'] or p['rain']!=s['rain'] or p.get('track','GREEN')!='GREEN':continue
        h=p['history']
        for a,b in zip(h,h[1:]):
            if b[0]!=a[0]+1 or b[1]!=a[1]+1 or b[0]>s['lap']:continue
            d=p['driver']
            if (d,a[0]) in deleted or (d,b[0]) in deleted:continue
            if trains is not None:
                before=trains.get((d,a[0]))
                after=trains.get((d,b[0]))
                if before is not None and after is not None and before!=after:continue
            key=(d,p.get('stint'),b[0])
            grouped[p['compound']][key]=(d,b[1],b[2]-a[2]-fuel-track)
    out={}
    for c,obs in grouped.items():
        g=list(obs.values())
        ages=[x[1] for x in g];pivot=median(ages)
        def slopes(group):
            levels=defaultdict(list)
            for d,a,v in group:levels[d].append(v)
            return [median(l) for l in levels.values() if len(l)>=2]
        full=slopes(g);early=slopes(x for x in g if x[1]<=pivot);late=slopes(x for x in g if x[1]>pivot)
        if len(full)<2:continue
        hinge=min(len(early),len(late))>=3
        if not hinge:early=late=full
        # Only positive excess pace loss is resettable. Keep signed estimates for audit.
        def params(values):
            mid=median(values)
            return [mid,median(abs(x-mid) for x in values)]
        out[c]=dict(n=len(full),lo=min(ages)-1,hi=max(ages),pivot=pivot,hinge=hinge,
                    early=params(early),late=params(late),changes=len(g),fuel=fuel,track=track,
                    allocation="positive net slope, zero external drift unless supplied")
    return out

def curve(stats,ages):
    a=np.asarray(ages,dtype=float)
    if not stats:return a*0,a*0
    # Continue the end segments. Uncertainty includes the entire unidentified
    # positive drift allocation, with more exposure beyond measured support.
    left=np.minimum(a,stats['pivot'])-stats['lo']
    right=np.maximum(a-stats['pivot'],0.)
    early,late=stats['early'],stats['late']
    mean=left*max(0,early[0])+right*max(0,late[0])
    band=left*early[1]+right*late[1]
    extra=np.maximum(0,a-stats['hi'])+np.maximum(0,stats['lo']-a)
    envelope=band+mean+np.sign(a-stats["lo"])*extra*(max(0.,late[0])+late[1])
    return mean,envelope

def template(m,c,age):
    stats=m["rubber"].get(c)
    if not stats and m.get("session") and not m["offsets"][c][2].startswith("released"):
        # Unsupported replacement: neutral same-wear transport scenario.
        stats=m["rubber"].get(m["compound"])
        if stats:
            mu,b=curve(stats,age)
            old,ob=curve(stats,m["age"])
            return mu-old+m["offsets"][c][0],b-ob
    cost,mad=curve(stats,age)
    # Same-type gain resets from the current age, other offsets are field-level
    # comparisons and cannot inherit a reset from the original compound.
    center,anchor_band=curve(stats,m["age"]) if c==m["compound"] else (0.,0.)
    return cost-center+m["offsets"][c][0],mad-anchor_band

def duration_stress(m,c,age,length):
    """Extra wear exposure in seconds for a contiguous simulated stint."""
    limit=m['rubber'].get(c,{}).get('hi',0)
    def ss(n):
        k=np.maximum(0,n-limit)
        return k*(k+1)*(2*k+1)/6
    return m['sd']*(ss(age+length)-ss(age))/m['span']**2

def regret(central,stress):
    high=central+stress
    def excess(x):
        best=x.min(axis=-1,keepdims=True)
        return x-np.where(np.isfinite(best),best,0)
    return np.maximum(excess(central),excess(high))

def simulate(m,w,rng,R,N):
    base=m["compound"];ages=np.arange(1,R+1)
    old_age=m['age']+ages
    fresh={}
    for c in m["offsets"]:
        mu,band=template(m,c,ages)
        # One persistent curve perturbation per set type and world, not IID laps.
        u=rng.uniform(-1,1,(N,1))
        offset=w["shifts"][c]-m["offsets"][c][0]
        fresh[c]=mu[None,:]+offset[:,None]+u*band
        if c==base:
            om,ob=template(m,c,old_age)
            w["old"]=om[None,:]+u*ob+m["p"]["slope"]*ages
            w["gain"]=-fresh[c][:,0]
    w["fresh"]=fresh
