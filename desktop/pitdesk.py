"""Native pit intervention inspector and common-axis race review."""
import tkinter as tk
from tkinter import ttk
from adaptive import fresh

INK="#f1f7f4";DARK="#111917";PANEL="#1a2623";GREEN="#79edac";GRAY="#a3bbb3";AMBER="#f4c56b";BLUE="#86c9fa"
def fmt(x):
    return "—" if x is None else f"{x:.2f}"
def pct(x):
    return "—" if x is None else f"{x:.0%}"
def span(values):
    return " / ".join(map(str,values)) if values else "—"
def interval(values):
    return ", ".join(f"L{a}–{b}" if a!=b else f"L{a}" for a,b in values) or "No entry window"
def plan(x):
    return "Stay out" if x is None else f"L{x}"
def band(q):
    return " / ".join(map(fmt,q)) if q else "Unavailable"

class PitDesk:
    def __init__(self,ui):
        self.ui=ui
        self.page=ttk.Frame(ui.tabs,padding=(10,7));ui.tabs.add(self.page,text="Pit stop intelligence")
        self.header=tk.StringVar()
        tk.Label(self.page,textvariable=self.header,bg=DARK,fg=GREEN,font=("Bahnschrift",16),anchor="w").pack(fill="x")
        self.note=tk.StringVar()
        ttk.Label(self.page,textvariable=self.note,wraplength=1120,foreground=GRAY).pack(fill="x",pady=(1,7))
        cards=ttk.Frame(self.page);cards.pack(fill="x")
        self.boxes=[]
        for i,title in enumerate(("01    SET & WINDOW","02    PIT COST   /   s","03    POSITION   /   SUBFIELD","04    SHARED BOX")):
            cards.columnconfigure(i,weight=1,uniform="card")
            frame=tk.Frame(cards,bg=PANEL,padx=10,pady=7)
            frame.grid(row=0,column=i,sticky="nsew",padx=(0,6))
            tk.Label(frame,text=title,fg=GRAY,bg=PANEL,font=("Segoe UI Semibold",9),anchor="w").pack(fill="x")
            values=[tk.StringVar() for _ in range(2)]
            for var,color,font in zip(values,(INK,GRAY),(("Bahnschrift",13),("Segoe UI",9))):
                tk.Label(frame,textvariable=var,fg=color,bg=PANEL,font=font,anchor="w",justify="left").pack(fill="x")
            self.boxes.append(values)
        self.mode=ttk.Notebook(self.page)
        self.mode.pack(fill="both",expand=True,pady=(10,4))
        self.grids=[]
        for label,cols,widths in (
            ("Strategy alternatives",("Action / entry","Target","Mean s","Δ ref","P90 Δ","MCSE","P10/50/90","Traffic","Loss","Age beyond","Rule","Basis"),(145,110,70,65,66,60,95,65,60,78,74,95)),
            ("Rival response",("Target","Purpose","Our stop","Response","Rival set","At lap","P(ahead)","Lead s","Window in"),(75,110,90,100,110,70,85,70,80)),
            ("Weather stress",("Surface","Onset","Entry","Set","Payback","Hold − pit s","Reversal s","Earlier +s","Later +s","Faster*"),(150,75,75,110,95,100,95,85,85,80))):
            view=ttk.Frame(self.mode);self.mode.add(view,text=label)
            table=ttk.Treeview(view,columns=cols,show="headings",height=7,selectmode="browse")
            for col,width in zip(cols,widths):
                table.column(col,width=width,anchor="center");table.heading(col,text=col)
            table.tag_configure("selected",foreground=GREEN)
            scroll=ttk.Scrollbar(view,command=table.yview);table.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right",fill="y");table.pack(fill="both",expand=True)
            self.grids.append(table)
        self.curves=tk.Canvas(self.mode,height=150,bg=DARK,highlightthickness=0)
        self.mode.add(self.curves,text="Tyre evidence")
        self.curves.bind("<Configure>",self.plot)
        self.caption=tk.StringVar()
        ttk.Label(self.page,textvariable=self.caption,foreground=AMBER,wraplength=1110).pack(fill="x")
        bottom=ttk.Frame(self.page);bottom.pack(fill="x",pady=(5,0))
        scroll=ttk.Scrollbar(bottom);scroll.pack(side="right",fill="y")
        self.details=tk.Text(bottom,height=7,yscrollcommand=scroll.set,wrap="word",relief="flat",padx=10,pady=5,fg=INK,bg=PANEL,font=("Segoe UI",10))
        self.details.pack(fill="x");scroll.configure(command=self.details.yview)
        self.grids[0].bind("<<TreeviewSelect>>",self.describe)
        self.mode.bind("<<NotebookTabChanged>>",self.describe)
        self.last=None
    def plot(self,*_):
        import numpy as np
        from tyres import template
        r=getattr(self,'record',None)
        if not r or not r.get("strategy") or self.mode.index("current")!=3:return
        chart=self.curves;chart.delete("all");m=r['model'];o=r['origin']
        w=max(chart.winfo_width(),510);h=max(chart.winfo_height(),145)
        stats=m.get('rubber') or {};history=o['history']
        high=int(max([o['age']+o['remaining']]+[a['hi'] for a in stats.values()]))
        X=lambda a:55+(w-85)*a/high
        a=np.arange(1,high+1)
        curves={}
        ymin,ymax=min(y for _,_,y in history)-.3,max(y for _,_,y in history)+.3
        for c,v in stats.items():
            if c!=o['compound'] and not m['offsets'][c][2].startswith('released'):continue
            y,b=template(m,c,a);y+=m['level']
            b=np.abs(b)
            curves[c]=y,b
            ymin=min(ymin,min(y-b));ymax=max(ymax,max(y+b))
        Y=lambda v:32+(h-62)*(ymax-v)/(ymax-ymin)
        for v in np.linspace(ymin,ymax,4):
            chart.create_line(55,Y(v),w-30,Y(v),fill='#344440')
            chart.create_text(26,Y(v),text=f"{v:.2f}",fill=GRAY)
        for v in range(0,high+1,max(1,high//10)):
            chart.create_text(X(v),h-14,text=str(v),fill=GRAY)
        chart.create_text(8,12,text=f"L{o['lap']}   /   seconds by tyre age   ·   ● measured {o['code']}   ·   model pace at current track level",fill=INK,anchor='w')
        colors={'HARD':INK,'MEDIUM':'#ffd558','SOFT':'#ff716e','INTERMEDIATE':GREEN,'WET':BLUE}
        for j,(c,(y,b)) in enumerate(curves.items()):
            lo,hi=stats[c]['lo'],stats[c]['hi'];col=colors[c]
            chart.create_text(500+164*j,12,anchor='w',text=f"{c} {lo:g}–{hi:g}",fill=col)
            pts=[(X(t),Y(z)) for t,z in zip(a,y+b) if lo<=t<=hi]+[(X(t),Y(z)) for t,z in zip(a[::-1],(y-b)[::-1]) if lo<=t<=hi]
            if len(pts)>2:chart.create_polygon(*pts,fill=col,stipple='gray25')
            for k in range(1,len(a)):
                chart.create_line(X(k),Y(y[k-1]),X(k+1),Y(y[k]),fill=col,width=2,dash=() if lo<=k<hi else (3,5))
        for _,t,z in history:chart.create_oval(X(t)-4,Y(z)-4,X(t)+4,Y(z)+4,fill=INK,outline=DARK)
        if not curves:chart.create_text(w*.65,h*.55,text="Insufficient age contrasts for a fitted curve",fill=AMBER)
    def describe(self,*_):
        if not hasattr(self,"record"):return
        r=self.record or {};intel=r.get("pit_intel");ctl=r.get("control",{})
        lines=[]
        if not intel:
            self.caption.set("No supported intervention at this crossing.")
            lines.append(ctl.get("rule","Waiting for released timing."))
            if ctl.get("loss"):
                lines.append(f"{ctl['track']} stress only · from L{ctl['reference']} green model · net P10 / median / P90 {band(ctl['loss'])} s")
                lines.append(ctl["reason"])
        else:
            index=self.mode.index("current")
            data=r["strategy"];self.plot()
            caption=(f"Δ vs {data['reference']}   ·   Rejoin within {intel['field']} cars   ·   Age beyond = laps outside upper evidence range. Select row for details.",
                     "L+3 paired scenarios · positive lead means ahead. Rival actions are hypotheses. Overcut waits one lap.",
                     "* Faster on first changed set lap within stress draws. No weather probabilities. Reversal after one changed lap. Clean air only.",
                     "Current driver anchor · field contrasts confound drivers. Bands show slope dispersion. Dashes extend beyond measured ages.")
            self.caption.set(caption[index])
            pick=self.grids[0].selection()
            item=self.options.get(pick[0],data["choice"]) if pick else data["choice"]
            if index==0 and pick and pick[0]=='wait':lines.append("Reassess next crossing. The row uses the projected continuation below, without committing to a booking.")
            lines.append(f"Time   {data['mean']}     /     Downside   {data['risk']}     /     Protect   {data['protect']}     /     Robust   {data['robust']}     /     {data['quality']}")
            if index==2:
                z=data['surface']
                lines.append(f"Recent rain share {pct(z.get('rain_share'))}  ·  track Δ {fmt(z.get('track_change'))} °C  ·  air {fmt(z.get('air'))} °C  ·  RH {fmt(z.get('humidity'))}%   /   surface grip unknown")
            if index==0:
                lines.append(r["reason"])
                contrast=item.get("paired")
                if contrast:
                    lines.append(f"Selected minus {contrast['other']}   {contrast['delta']:+.2f} s · P10–90 {contrast['p10']:+.2f} to {contrast['p90']:+.2f} · MCSE {contrast['se']:.3f}")
                lines.append(f"Time above fastest feasible plan {fmt(item.get('opportunity_cost'))} s · {item['count']} additional stops")
                lines.append(f"{item['label']}   ·   first-lap benefit vs hold {fmt(item.get('gain'))} s   ·   payback {('L'+str(item['payback'])) if item.get('payback') else '—'}   ·   worst-decile Δ {fmt(item['cvar'])} s   ·   wear stress +{fmt(item['stress_wear'])} s")
                lines.append(f"Free-path position recovery {pct(item['recovery'])}   ·   queue {fmt(item['queue'])} s   ·   blocked +{fmt(item.get('blocked'))} s   ·   {('screened' if item['screen'] else 'scenario only')}   ·   no passing probability")
            lines.append(f"Rival {(r.get('threat') or {}).get('code','—')}   ·   window overlap {('yes' if data['threat'] else 'unconfirmed')}   ·   scenarios {', '.join(data['tactics']) or '—'}")
            v=intel["phases"];stress=intel["stress"]
            if index==1 and not intel["rival"]:lines.append("No identifiable rival with two admissible timings and a common three-lap projection.")
            if index==2 and not intel["weather"]:lines.append("No alternative surface path in the feasible horizon.")
            if data["crossover"]:
                lines.append(f"Unchanged surface · {data['choice']['compound']}   /   {interval(r['window'])}. Drying and wetting paths are separate.")
                cross=data["crossover"][0]
                lines.append(f"{cross['path']} assumption · prepare {cross['compound']} for L{cross['entry']} only under that path.")
            if item["entry"] and item["compound"]==r['diagnostics']['newcompound']:
                timing=next((a['rejoin'] for a in r['rows'] if a['lap']==item['entry']),{})
                lines.append(f"Lane proxy {fmt(timing.get('pit_entry_s'))} / {fmt(timing.get('pit_exit_s'))} s · ahead {', '.join(timing.get('ahead',[])) or '—'} · behind {', '.join(timing.get('behind',[])) or '—'}")
            lines.append(f"{v['pairs']} released stops · lane {fmt(v['lane'])} s · in/out excess {fmt(v['entry'])} / {fmt(v['outlap'])} s · warm-up embedded · recovery lap & passing probability unknown")
            lines.append(f"Mean loss scenarios · green {stress['Green']:.2f} s · SC {stress['SC']:.2f} s · VSC {stress['VSC']:.2f} s · pit access {intel['access']} · {intel['rule']}")
            lines.append(f"Local trend {intel['local']:+.3f} s/lap · shared {fmt(intel['shared'])} · nonlinear wear stress {plan(intel['stress_entry'])} · {r['pit_summary']['basis']}")
            if r.get("two_stop"):lines.append("Two-stop scenario · "+str(r["two_stop"]["stops"])+" · P10 / median / P90 "+band(r["two_stop"]["quantiles"])+" s")
        self.details.configure(state="normal");self.details.delete("1.0","end")
        self.details.insert("1.0","\n".join(lines));self.details.configure(state="disabled")
    def refresh(self,s):
        if self.ui.tabs.select()!=str(self.page):return
        r=s.record
        stale=bool(r and r["rows"] and not fresh(s.field,s.driver,s.models.get(s.driver),s.clock.now))
        key=(s.journal.path,len(s.records),stale,s.clock.complete)
        if self.last==key:return
        self.last=key;self.record=r
        for g in self.grids:g.delete(*g.get_children())
        for a,b in self.boxes:a.set("Unavailable");b.set("—")
        self.curves.delete("all")
        if not r:
            self.header.set("Awaiting a confirmed crossing");self.note.set("Step a lap or advance to the next window.")
            self.describe();return
        o=r["origin"];info=r.get("pit_intel");prev=r.get("previous")
        status="HISTORICAL" if s.clock.complete else "EXPIRED" if stale else r["recommendation"]
        self.header.set(f"{o['code']}   /   L{o['lap']}     {status}     ·     {o['stamp']:.2f} s")
        self.note.set(r["reason"]+"    Previous  "+(f"L{prev[0]} {prev[1]}" if prev else "—"))
        if info:
            data=r["strategy"];choice=data["choice"];pit=r["pit_summary"]
            display=choice if choice["entry"] else next((x for x in data['rows'] if x['entry']),choice)
            target=choice["compound"] if choice['entry'] else "HOLD"
            cards=[(f"{o['compound']}  /  {o['age']:g} laps",(f"{target}   /   see Weather stress" if data['crossover'] else f"{target}   ·   {interval(r['window'])}")+f"\n{data['quality']}   /   spares assumed"),
                   (f"Net {pit['total'][1]:.2f}  ·  box {fmt((pit['stationary'] or [None,None])[1])}",
                    f"P10–90   {pit['total'][0]:.2f} – {pit['total'][2]:.2f}\n{info['worlds']} draws   /   warm-up embedded"),
                   (f"{plan(display['entry'])}    {span(display.get('position'))}",
                    f"Loss {pct(display.get('lost'))}   ·   traffic {pct(display.get('traffic'))}\n{info['field']} cars   /   first post-stop crossing"),
                   ((info["teammate"] or "No current peer"),f"{interval(info['team_window'])}\nQueue {fmt(display.get('queue'))} s mean   /   {info['access']}")]
            for pair,vals in zip(self.boxes,cards):
                for label,value in zip(pair,vals):label.set(value)
            stops,rivals,weather=self.grids;self.options={}
            def insert(key,label,row):
                self.options[key]=row
                stops.insert("","end",iid=key,tags=("selected",) if choice==row else (),values=(label,row["compound"],fmt(row["mean"]),fmt(row["delta"]),fmt(row["p90"]),fmt(row["se"]),span(row["position"]),pct(row["traffic"]),pct(row["lost"]),row["extra"],row["regulatory"],("limited" if row["extra"] else row["support"]) if row["screen"] else "stress"))
            if data["can_wait"]:insert("wait","Stay out · revisit",choice if choice['k']>1 else next(x for x in data['rows'] if x['label']==data['reference']))
            ordered=sorted(data['rows'],key=lambda x:(x['entry'] is not None,x["k"]!=1,x!=choice,x['k'],x['mean']))
            for j,row in enumerate(ordered):
                label=row["label"].split("  →")[0]
                insert(str(j),label if row['k']>1 or row["two"] else "Box · "+label,row)
            stops.selection_set("wait" if data["can_wait"] and choice["k"]>1 and choice["entry"] else str(ordered.index(choice)));stops.yview_moveto(0)
            for q in info["rival"]:
                rivals.insert("","end",values=(q["rival"],q["purpose"],q["our_entry"],q["response"],q["compound"] or "—",q["endpoint"],pct(q["ahead"]),fmt(q["mean_gap"]),q["window_in_laps"] if q["window_in_laps"]!=None else "—"))
            for x in info["weather"]:
                weather.insert("","end",values=(x["path"],x["onset"],x["entry"],x["compound"],plan(x["payback"]) if x["payback"] else "—",fmt(x["vs_no_stop"]),fmt(x["reversal"]),fmt(x["earlier"]),fmt(x["later"]),pct(x["conditional_faster"])))
        self.describe()

def review_plot(chart,strip,v,tyres):
    """Align pit markers and elapsed bands to the same numbered-lap axis."""
    b=v["branch"];n=b["origin_lap"];end=b["model"]["distance"];paired=v["matched"]
    w=max(320,chart.winfo_width());h=max(120,chart.winfo_height())
    x=lambda lap:110+(w-136)*lap/end
    chart.delete("all");strip.delete("all")
    for row,y,label in [(v["actual"],22,"Observed"),(b["events"],53,"GMG · W1")]:
        strip.create_text(6,y,text=label,fill=GRAY,anchor="w")
        for e in row:
            left,right=x(e["lap"]-1),x(e["lap"])
            strip.create_rectangle(left,y-4,right,y+4,fill=tyres.get(e["compound"],GRAY),outline="")
            if e.get("pit") or e.get("executed"):
                strip.create_line(right,y-8,right,y+8,fill=INK,width=2)
                strip.create_text(right,y-12,text=str(e["lap"]),fill=INK,font=("Consolas",8))
    for j,(c,color) in enumerate(tyres.items()):
        strip.create_text(110+j*112,74,text=c,fill=color,anchor="w",font=("Consolas",9))
    strip.create_line(x(n),4,x(n),64,fill=INK,dash=(3,2))
    actual=[]
    if paired["status"]=="PAIRED":
        values=paired["scenarios"]["Origin conditions"]["cumulative"]
        title="Single car   /   GMG − historical policy   ·   median & P10–90 band   ·   negative favors GMG"
    else:
        pace=b["model"]["level"]
        values=[[z-(j+1)*pace for z in q] for j,q in enumerate(b["quantiles"])]
        actual=[(a["lap"],a["stamp"]-b["origin_stamp"]-(a["lap"]-n)*pace) for a in v["actual"] if a["lap"]>=n]
        title="Single car   /   vs constant pace   ·   white observed   ·   green simulated median & P10–90   ·   unmatched"
    lo=min([0]+[q[0] for q in values]+[t for _,t in actual]);hi=max([0]+[q[2] for q in values]+[t for _,t in actual])
    y=lambda t:32+(hi-t)*(h-55)/max(.001,hi-lo)
    chart.create_text(10,12,text=title+f"   /   L{n}   ·   N={b['worlds']}",fill=INK,anchor="w")
    for t in {lo,hi,0}:
        chart.create_line(x(n),y(t),x(end),y(t),fill=AMBER if t==0 else "#354541",dash=(4,3))
        chart.create_text(x(n)-8,y(t),text=f"{t:+.1f}s",fill=GRAY,anchor="e")
    for j,(left,right) in enumerate(zip([[0,0,0]]+values,values),n):
        chart.create_polygon(x(j),y(left[0]),x(j),y(left[2]),x(j+1),y(right[2]),x(j+1),y(right[0]),fill="#265044")
        chart.create_line(x(j),y(left[1]),x(j+1),y(right[1]),fill=GREEN,width=2)
    chart.create_line(x(n),y(0),x(end),y(0),fill=AMBER,dash=(3,5))
    for (a,t),(d,u) in zip(actual,actual[1:]):
        if d==a+1:chart.create_line(x(a),y(t),x(d),y(u),fill=INK)
    for lap in (n,end):chart.create_text(x(lap),h-10,text=f"L{lap}",fill=GRAY)
