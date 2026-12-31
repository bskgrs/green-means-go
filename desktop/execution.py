"""One committed managed action and continuation in both counterfactual clocks."""
from intervention import surface_penalty


def route(m,arm):
    if arm=='Adaptive':return m['command']['stops']
    if arm=='Pit now':return next((x['stops'] for x in m['continuations'] if x['k']==1),None)
    if arm=='Wait one':return next((x['stops'] for x in m['continuations'] if x['k']>1),None)
    key={'Extend':'extend','Other tyre':'compound','Other stops':'count'}.get(arm)
    if key:return m['alternatives'].get(key)
    raise ValueError('Unknown managed arm')


def next_plan(m,plan,lap,executed,arm,innovation=0.,surface=None,factor=1.,movement=0.,queue=0.):
    """Reprice only compatible branches on a delayed first call or released regime change.
    The current innovation decays until a tyre change. No access to future draws.
    """
    n=m['origin']
    if lap==n:return plan
    if executed or not ((lap==n+1 and arm=='Wait one') or surface or factor!=1):return plan
    options=[]
    rho=m['p']['rho']
    for item in m['continuations']:
        k=item['k']-(lap-n)
        if k<1:continue
        cost=item['time']+innovation*sum(rho**j for j in range(1,k+1))
        if item['stops'] and k==1:cost+=movement*(factor-1)+queue
        if surface:
            previous=lap
            compound=m['compound']
            for end,new in [*item['stops'],[m['distance'],None]]:
                cost+=surface_penalty(compound,surface)*(end-previous)
                previous,compound=end,new
        options.append((cost,item['stops']))
    return min(options,key=lambda z:z[0])[1] if options else None


def command_at(plan,lap):
    if plan is None:raise ValueError('Infeasible intervention')
    return next((c for n,c in plan if n==lap+1),None)
