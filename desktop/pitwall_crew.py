"""Native pit-crew and field-scenario workspace."""
import tkinter as tk
from tkinter import ttk
import numpy as np

from grid import CONDITIONS,POLICIES,compare
from pitcrew import EVENT,statistics,population,archive_flags

GREEN="#77e5aa";MUTED="#abc0b6";PANEL="#192221";TEXT="#edf4ef"
def number(x):return "—" if x is None else f"{x:.2f}"
def band(values):return " / ".join(number(v) for v in values) if values is not None else "unavailable"
def selector(parent,label,values,width):
    frame=ttk.Frame(parent);frame.pack(side="left",padx=(0,10))
    ttk.Label(frame,text=label,foreground=MUTED).pack(anchor="w")
    box=ttk.Combobox(frame,values=values,state="readonly",width=width);box.current(0);box.pack()
    return box

class CrewDesk:
    def __init__(self,ui,lab,review):
        self.ui=ui;self.session=None;self.draw_key=None;self.output=None
        bar=ttk.Frame(lab);bar.pack(fill="x",before=ui.previewbtn,pady=3)
        self.mode=selector(bar,"Pit cost basis",("Team empirical","Manual service","Fixed total"),17)
        self.manual=selector(bar,"Manual service · s",("2.5","2","4","6","10"),6)
        self.policy=selector(bar,"Field response",POLICIES,19)
        self.worlds=selector(bar,"World budget",("32","96","192","384","Auto 384"),9)
        self.challenger=selector(bar,"Managed first call",("Adaptive","Pit now","Wait one","Extend","Other tyre","Other stops"),12)
        self.runbtn=ttk.Button(bar,text="Run field scenario",command=self.run);self.runbtn.pack(side="left",anchor="s")
        self.grid_note=tk.StringVar(value="Field scenarios use the latest supported origin.")
        options=ttk.Frame(lab);options.pack(fill="x",before=ui.labchart)
        self.conditions=selector(options,"Shared track scenario",CONDITIONS,24)
        ttk.Label(lab,textvariable=self.grid_note,foreground=GREEN).pack(before=ui.labchart,anchor="w")
        self.page=ttk.Frame(ui.tabs,padding=12);ui.tabs.add(self.page,text="Pit crew intelligence")
        self.head=tk.StringVar();self.sub=tk.StringVar();self.loss=tk.StringVar()
        tk.Label(self.page,textvariable=self.head,bg=PANEL,fg=GREEN,anchor="w",font=("Bahnschrift",19),padx=12,pady=7).pack(fill="x")
        ttk.Label(self.page,textvariable=self.sub,wraplength=1150,justify="left",padding=(6,7)).pack(fill="x")
        self.canvas=tk.Canvas(self.page,bg=PANEL,height=235,highlightthickness=0);self.canvas.pack(fill="both",expand=True)
        self.canvas.bind("<Configure>",lambda _:self.paint() if self.session else None)
        ttk.Label(self.page,text="PIT LOSS   /   remaining time relative to staying out",foreground=GREEN).pack(anchor="w",pady=(8,0))
        ttk.Label(self.page,textvariable=self.loss,wraplength=1180,justify="left",padding=6).pack(fill="x")
        self.gridpage=ttk.Frame(ui.tabs,padding=10);ui.tabs.add(self.gridpage,text="Grid simulation")
        self.gridlabel=tk.StringVar();ttk.Label(self.gridpage,textvariable=self.gridlabel,foreground=GREEN,wraplength=1160).pack(fill="x",pady=5)
        cols=("Driver","Completed lap","Set","Age","Stint","Entries","Elapsed s","Gap to managed s*","Status")
        self.table=ttk.Treeview(self.gridpage,columns=cols,show="headings",height=19)
        for col,width in zip(cols,(65,110,130,60,55,95,86,145,213)):
            self.table.heading(col,text=col);self.table.column(col,width=width,stretch=True)
        self.table.tag_configure("unsupported",foreground=MUTED)
        self.table.tag_configure("extra",foreground="#efbe68")
        self.table.pack(fill="both",expand=True)
        ttk.Label(self.gridpage,text="Simulated subfield · elapsed since fork · * latest common crossing · gold † = outside observed tyre age · unsupported ≠ retired.").pack(anchor="w",pady=5)
    def settings(self):
        return dict(service_mode=self.mode.get(),manual_service=float(self.manual.get()))
    def run(self):
        ui=self.ui
        if ui.job or ui.failed:return
        rec=ui.s.preview_origin
        if not rec or "grid" not in rec:
            self.grid_note.set("A current supported managed origin is required.");return
        ui.playing=False;ui.cancel.clear()
        snapshot=rec["grid"];policy=self.policy.get();budget=self.worlds.get();worlds=int(budget.split()[-1])
        manual=float(self.manual.get());mode=self.mode.get();arm=self.challenger.get()
        conditions=self.conditions.get()
        ui.submit(lambda:compare(snapshot,policy,worlds,mode,manual,ui.cancel,challenger=arm,conditions=conditions,converge=budget.startswith("Auto")),"grid")
    def grid_result(self,result):
        self.output=result
        self.ui.tabs.select(self.gridpage);self.display(result)
    def display(self,r):
        self.table.delete(*self.table.get_children())
        if not r:
            self.gridlabel.set("Run a paired field scenario from Strategy lab, or finish replay for the first committed grid origin.");return
        if r.get("example") is None:
            self.gridlabel.set(f"{r['status']} · budget {r.get('worlds',0)} · completed {r.get('completed',0)} · paired N={r.get('paired',0)} · unsupported {r.get('unsupported',0)} · MCSE and convergence unavailable · "+str(r.get("reason") or r.get("excluded_worlds") or "Interrupted"));return
        msg=f"{r['policy']}   /   {r['mode']}   ·   cutoff {r['cutoff']:.3f} s   ·   {r['supported']} supported cars   ·   {r['paired']}/{r['worlds']} paired worlds"
        if r["paired"] and r.get("distinct_paths")!=0:
            msg+=f"\nΔ vs {r['reference']} {r['mean']:+.2f} s   ·   P10/50/90 {band(r['quantiles'])} s   ·   MCSE {number(r['mcse'])} s   ·   Faster among valid pairs {r['prob_faster']:.1%}   ·   remaining time P10/50/90 {band(r['time_band'])} s"
        msg+=f"\nBudget {r['worlds']} · attempted {r['attempted']} · completed {r['completed']} · paired N={r['paired']} · unsupported {r['unsupported']} · half means {band(r.get('half_means'))} s · {r.get('call','INDETERMINATE')} · example world {r['example']['world']} · "+r["conditions"]
        msg+=f" · tyre-age extrapolation in {r.get('age_extrapolation_pairs',0)} pairs"
        if r.get('limits'):msg+='\n'+' · '.join(r['limits'])
        if r.get("identical_paths") is not None:
            msg+=f" · {r['identical_paths']} identical action paths / {r['distinct_paths']} distinct"
        if r.get("identical_paths")==r['paired']:
            msg+=" · No distinct intervention. Choose another action."
        elif r.get('distinct_paths'):
            msg+=f" · distinct-only mean Δ {r['distinct_mean']:+.2f} s · expected {r['expected_time']:.2f} s" 
        elif r["mean"]==0 and r.get("mcse")==0:
            msg+=" · elapsed times tied. For an explicit intervention choose Pit now in Strategy lab."
        if r.get("horizons"):msg+=" · end laps "+str(r["horizons"])
        if r["excluded_worlds"]:msg+="\n"+str(r["excluded_worlds"])
        self.gridlabel.set(msg);self.grid_note.set(msg.split("\n")[0])
        roster=self.session.field.roster
        if r["relative_gap"]:
            msg+="\nPaired finish-gap change, common classified distance (s): "+", ".join(f"{roster[d][0]} {v['mean']:+.2f} (n={v['n']})" for d,v in r["relative_gap"].items())
            self.gridlabel.set(msg.replace("common classified distance","same completed distance"))
        for d,x in r["example"]["drivers"].items():
            extra=x.get("age_extrapolated",False)
            self.table.insert("","end",tags=("extra",) if extra else (),values=(roster[d][0],x["lap"],x["compound"],str(x["age"])+(" †" if extra else ""),x["stint"],",".join(str(z[0]) for z in x["stops"]) or "—",number(x["elapsed"]),number(x["common_crossing_gap_s"]),x["status"]))
        for d,why in r["excluded"].items():
            status="UNSUPPORTED · "+("set unknown" if "25th" in why else "no pace model")
            self.table.insert("","end",tags=("unsupported",),values=(roster[d][0],"—","—","—","—","—","—","—",status))
    def refresh(self,s):
        if s is not self.session:
            self.session=s;self.output=None;self.draw_key=None;self.display(None)
        ui=self.ui
        if ui.finished and self.output is None and ui.finished.get("grid_ex_ante"):
            self.output=ui.finished["grid_ex_ante"];self.display(self.output)
        if ui.tabs.select()!=str(self.page):return
        key=(id(s),len(s.records))
        if key!=self.draw_key:self.paint();self.draw_key=key
    def paint(self):
        s=self.session;code=EVENT[s.field.session];team=s.field.roster[s.driver][1]
        a=statistics(code,team)
        self.head.set(team+"    /    stationary service")
        if a:
            self.sub.set(f"{a['n']} stops · {a['events']} races   |   median {a['median']:.2f} s   ·   mean {a['mean']:.2f}   ·   SD {number(a['sd'])}   ·   IQR {a['iqr']:.2f}   ·   P10–90 {a['p10']:.2f}–{a['p90']:.2f}   ·   fastest {a['fastest']:.2f}   ·   maximum {a['maximum']:.2f} s\nObserved >5 s {a['slow_fraction']:.1%}   ·   race-block P10–90 of mean {band(a['mean_block_band'])} s. Cutoff: before this race. DHL 2023 archive + earlier completed 2025 OpenF1 races, release proxy. Crew transfer assumed.")
            flags,archive_n=archive_flags().get(team,(0,0))
            note=f"{flags} of {archive_n} flagged irregular in 2023." if archive_n else "No same-name 2023 crew history."
            self.sub.set(self.sub.get()+"\n"+note+" OpenF1 has no equivalent cause label. Slow stops include other work and delays.")
        else:self.sub.set("No same-team history available at this cutoff. Previous constructor names are not pooled. Scenario cost only unless released circuit totals exist.")
        cv=self.canvas;cv.delete("all");w=max(400,cv.winfo_width());h=max(160,cv.winfo_height())
        teams=sorted({v[1] for v in s.field.roster.values()});starts=140;end=w-125
        # Log seconds keep exceptionally slow observations visible at their actual coordinate.
        rows=[(t,[v for xs in population(code,t).values() for v in xs]) for t in teams]
        all_values=[x for _,xs in rows for x in xs]
        if not all_values:return
        low,high=np.log(min(all_values)),np.log(max(all_values))
        def x(value):return starts+(end-starts)*(np.log(value)-low)/max(high-low,.001)
        cv.create_text(10,12,anchor="w",text="STATIONARY SERVICE  /  individual stops · IQR boxes · P10–90 whiskers · median dot · gold mean · log seconds",fill=MUTED)
        for i,(t,xs) in enumerate(rows):
            y=36+i*(h-62)/max(1,len(rows))
            cv.create_text(10,y,anchor="w",text=t,fill=GREEN if t==team else TEXT)
            for v in xs:cv.create_line(x(v),y-3,x(v),y+3,fill="#68a486" if t==team else "#708f9c")
            if xs:
                q10,q25,med,q75,q90=np.quantile(xs,[.1,.25,.5,.75,.9]);cv.create_line(x(q10),y,x(q90),y,fill=TEXT);cv.create_rectangle(x(q25),y-4,x(q75),y+4,outline=TEXT);cv.create_line(x(np.mean(xs)),y-7,x(np.mean(xs)),y+7,fill="#efbe68");cv.create_oval(x(med)-3,y-3,x(med)+3,y+3,fill=GREEN,outline=TEXT)
            cv.create_text(w-10,y,anchor="e",text=f"n={len(xs)}  {sum(v>5 for v in xs)/len(xs):.0%} >5s" if xs else "n=0",fill=MUTED)
        for tick in (2,3,5,10,20,40,80,160):
            if min(all_values)<=tick<=max(all_values):cv.create_text(x(tick),h-10,text=f"{tick}s",fill=MUTED)
        r=s.record or {};z=r.get("pit_summary")
        self.loss.set((f"L{r['origin']['lap']}   ·   {z['basis']}   ·   {z['circuit_pairs']} bound service pairs / {z['total_pairs']} comparable total-loss pairs\nStationary P10/50/90 {band(z['stationary'])} s    ·    net pit loss P10/50/90 {band(z['total'])} s    ·    mean pit cost vs fixed-total scenario {z['pit_now_mean_delta']:+.2f} s\nTransit, inlap/outlap and warm-up remain joint. Rejoin traffic and teammate queue are separate scenario charges." if z else "Current origin has insufficient green-running or pace evidence. Historical service statistics remain available."))
    def review_lines(self,v):
        rows=["MULTI-CAR   /   observed schedule · first common fork L"+str(v.get("grid_origin_lap","—"))]
        matched=v.get("grid_matched",{})
        if "reason" in matched:rows.append("Unavailable · "+matched["reason"])
        for key,x in matched.items():
            if isinstance(x,dict) and x.get("status")=="CANCELLED":rows.append(key+" · cancelled")
            if isinstance(x,dict) and "worlds" in x:
                rows.append(f"{key} · budget {x['worlds']} · completed {x['completed']} · paired N={x['paired']} · unsupported {x['unsupported']} · Δ {number(x.get('mean'))} s · MCSE {number(x.get('mcse'))} s · half means {band(x.get('half_means'))} · {x.get('call','INDETERMINATE')}")
                if x.get("endpoint") is not None:
                    full=x["full_summary"]
                    order=x['order_delta']
                    gaps=', '.join(f"#{d} {v['mean']:+.2f}s (n={v['n']})" for d,v in x['relative_gap'].items())
                    rows.append(f"Common Δ P10/50/90 {band(x.get('quantiles'))} s · subfield rank Δ {number(order['mean'])} (n={order['n']}) · gap Δ vs {gaps or '—'}")
                    rows.append("Limits · "+', '.join(x.get('limits',[])))
                    freq="—" if full["faster"] is None else f"{full['faster']:.1%}"
                    rows.append(f"Common L{x['endpoint']} · faster in {number(100*x['prob_faster'])+'%' if x['paired'] else '—'} of valid pairs · final laps {x['horizons']}")
                    rows.append(f"Full L{full['endpoint']} · N={full['n']}/{x['worlds']} · excluded {full['excluded']} · Δ {number(full['mean'])} s · MCSE {number(full['mcse'])} s · halves {band(full['halves'])} · faster among pairs {freq}")
                if x.get("excluded_worlds"):rows.append(str(x["excluded_worlds"]))
        return rows
