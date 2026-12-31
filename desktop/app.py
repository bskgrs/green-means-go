"""GREEN MEANS GO — native research pit wall. Run with the project Python."""
import argparse
import sys
import json
import time
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
# Public demo has no external replay data. Historical replay is opt-in.
if __name__ == "__main__":
    if "--historical" not in sys.argv:
        from public_demo import main
        main()
        raise SystemExit(0)
    sys.argv.remove("--historical")
    if not (Path(__file__).resolve().parent / "season_2025.json").is_file():
        raise SystemExit("Historical replay requires authorized, hash-matching local season bundle. Use the default synthetic demo.")
from season import restore, status as event_status
from timing import Archive,CATALOG,BASE
from telemetry import Telemetry
from live import AdaptiveSession as Session
from adaptive import fresh
from classification import final_result

BG="#101716"; PANEL="#192221"; TEXT="#edf4ef"; MUTED="#a7b9b2"; GREEN="#77e5aa"; GOLD="#efca7d"
TYRES={"SOFT":"#ff686e","MEDIUM":"#f5ce57","HARD":"#e8eeee","INTERMEDIATE":"#68ca7e","WET":"#64aeef"}
TEAMS={"McLaren":"#ffa445","Red Bull Racing":"#79a6ff","Ferrari":"#ff767a","Mercedes":"#61dac3","Williams":"#69a9ff","Aston Martin":"#5cd1a4","Alpine":"#e69bce","Haas F1 Team":"#d0d6d5","Racing Bulls":"#a1b9ff","Kick Sauber":"#94e75d"}
def num(x,n=1):return "—" if x is None else f"{x:.{n}f}"
def windows(xs):return ", ".join(f"L{a}" if a==b else f"L{a}–{b}" for a,b in xs) or "—"
def tm(x):return f"{int(x)//3600:02}:{int(x)//60%60:02}:{int(x)%60:02}"
def text_area(p,height=8):
    w=tk.Text(p,height=height,bg=PANEL,fg=TEXT,wrap="word",font=("Segoe UI",10),bd=0,padx=12,pady=8)
    w.pack(fill="both",expand=True);w.configure(state="disabled");return w
def put(w,s):
    w.configure(state="normal");w.delete("1.0","end");w.insert("1.0",s);w.configure(state="disabled")
def table(p,cols,widths,height=12):
    frame=ttk.Frame(p);frame.pack(fill="both",expand=True)
    w=ttk.Treeview(frame,columns=cols,show="headings",height=height)
    for c,size in zip(cols,widths):
        w.heading(c,text=c);w.column(c,width=size,minwidth=30,anchor="w" if c in ("Driver","Plan","State","Signal") else "center",stretch=True)
    bar=ttk.Scrollbar(frame,command=w.yview);w.configure(yscrollcommand=bar.set)
    w.pack(side="left",fill="both",expand=True);bar.pack(side="right",fill="y");return w
def chart(p,height):
    w=tk.Canvas(p,height=height,bg=PANEL,highlightthickness=0)
    w.pack(fill="x",padx=4,pady=3);return w
def plot(w,series,title,units="s"):
    w.delete("all");W=max(w.winfo_width(),200);H=int(w.cget("height"));w.create_text(8,9,anchor="nw",fill=MUTED,text=title,font=("Segoe UI",9))
    pts=[v for color,points in series for v in points if v[1] is not None]
    if not pts:return
    xmin=min(x for x,y in pts);xmax=max(x for x,y in pts);lo=min(y for x,y in pts);hi=max(y for x,y in pts)
    def point(x,y):return (52+(W-66)*(x-xmin)/max(1,xmax-xmin),H-20-(H-53)*(y-lo)/max(.001,hi-lo))
    for y in (lo,hi):
        _,b=point(xmin,y);w.create_line(49,b,W-10,b,fill="#334540");w.create_text(45,b,anchor="e",fill=MUTED,text=num(y,1),font=("Consolas",8))
    for color,points in series:
        prev=None
        for x,y in points:
            if y is None:prev=None;continue
            curr=point(x,y)
            if prev and x==prev[0]+1:w.create_line(*prev[1],*curr,fill=color,width=2)
            else:w.create_oval(curr[0]-2,curr[1]-2,curr[0]+2,curr[1]+2,fill=color,outline="")
            prev=x,curr
    w.create_text(52,H-5,anchor="w",fill=MUTED,text=f"L{xmin}",font=("Consolas",8))
    w.create_text(W-12,H-5,anchor="e",fill=MUTED,text=f"L{xmax}  /  {units}",font=("Consolas",8))

class PitWall:
    def __init__(self,root,repo=None,logdir=None):
        self.root=root;self.repo=repo;self.logdir=logdir;self.pool=ThreadPoolExecutor(1);self.job=None
        self.playing=False;self.failed=False;self.finished=None;self.cancel=Event()
        root.title("Green Means Go  /  Race Strategy");root.geometry(f"{min(1390,root.winfo_screenwidth()-24)}x{min(875,root.winfo_screenheight()-80)}");root.minsize(1000,650);root.configure(bg=BG)
        st=ttk.Style();st.theme_use("clam")
        st.configure(".",background=BG,foreground=TEXT,font=("Segoe UI",10))
        st.configure("TButton",background="#273832",padding=(9,6));st.map("TButton",background=[("active","#365042")])
        st.configure("Go.TButton",background=GREEN,foreground="#0c2214",font=("Segoe UI Semibold",10))
        st.configure("Treeview",background=PANEL,fieldbackground=PANEL,foreground=TEXT,rowheight=22,borderwidth=0,font=("Consolas",9))
        st.configure("Treeview.Heading",background="#27342f",foreground=MUTED,font=("Segoe UI",9))
        st.map("Treeview",background=[("selected","#34584a")])
        st.configure("TNotebook.Tab",padding=(8,7));st.map("TNotebook.Tab",background=[("selected","#30463a")])
        st.configure("TCombobox",fieldbackground=PANEL,foreground=TEXT);st.map("TCombobox",fieldbackground=[("readonly",PANEL)],foreground=[("readonly",TEXT)])
        root.option_add("*TCombobox*Listbox.background",PANEL);root.option_add("*TCombobox*Listbox.foreground",TEXT)
        st.configure("Panel.TFrame",background=PANEL);st.configure("Note.TLabel",background=PANEL,foreground=MUTED,font=("Segoe UI",9))
        for sty in ("TNotebook","TNotebook.Tab","TButton","TCombobox","Treeview","Treeview.Heading","TScrollbar","TCheckbutton"):
            st.configure(sty,borderwidth=0,bordercolor=BG,lightcolor=BG,darkcolor=BG,arrowcolor=MUTED)
        st.configure("TScrollbar",background="#293a34",troughcolor=PANEL)
        st.configure("TNotebook.Tab",background=BG,foreground=MUTED,padding=(15,7))
        st.map("TNotebook.Tab",background=[("selected",PANEL)],foreground=[("selected",GREEN)])
        st.configure("Horizontal.TProgressbar",background=GREEN,troughcolor="#24322c",borderwidth=0,thickness=3)
        header=ttk.Frame(root,padding=(15,6));header.pack(fill="x")
        tk.Label(header,text="▰  GREEN MEANS GO",foreground=GREEN,background=BG,font=("Segoe UI Black",19)).pack(side="left")
        ttk.Label(header,text="   RACE CONTROL    /    0.6",foreground=MUTED,font=("Bahnschrift",11)).pack(side="left")
        ttk.Label(header,text="NO HESITATION. NO EXCUSES. JUST RACE.",foreground=MUTED,font=("Consolas",9)).pack(side="right")
        bar=ttk.Frame(root,padding=(13,4));bar.pack(fill="x")
        self.season=ttk.Combobox(bar,state="readonly",values=["2025"],width=5);self.season.current(0);self.season.pack(side="left")
        self.race=ttk.Combobox(bar,state="readonly",values=[f"{i:02}. {v[0]} · {event_status(sid,self.repo or BASE)}" for i,(sid,v) in enumerate(CATALOG.items(),1)],width=35);self.race.current(0);self.race.pack(side="left")
        self.driver=ttk.Combobox(bar,state="readonly",width=13);self.driver.pack(side="left",padx=5)
        self.race.bind("<<ComboboxSelected>>",lambda e:self.restart(True));self.driver.bind("<<ComboboxSelected>>",lambda e:self.restart(False))
        self.buttons={}
        for n,fn in [("Start",self.play),("Pause",self.pause),("Step lap",lambda:self.command("step")),("Next window",lambda:self.command("window")),("Restart",self.restart),("Finish replay",lambda:self.command("end"))]:
            w=ttk.Button(bar,text=n,command=fn,style="Go.TButton" if n=="Start" else "TButton");w.pack(side="left",padx=2);self.buttons[n]=w
        self.speed=ttk.Combobox(bar,state="readonly",values=["1×","30×","120×","600×"],width=6);self.speed.current(2);self.speed.pack(side="left",padx=5)
        self.clock=tk.StringVar();ttk.Label(header,textvariable=self.clock,foreground=GREEN,font=("Consolas",11)).pack(side="left",padx=15)
        self.progress=ttk.Progressbar(root);self.progress.pack(fill="x",padx=14,pady=4)
        self.status=tk.StringVar();ttk.Label(root,textvariable=self.status,foreground=MUTED,padding=(15,4)).pack(side="bottom",fill="x")
        self.tabs=ttk.Notebook(root);self.tabs.pack(fill="both",expand=True,padx=12,pady=8)
        pages=[]
        for label in ["Pit wall","Competitor windows","Strategy lab","Decision history","Actual vs GMG"]:
            page=ttk.Frame(self.tabs,padding=8);self.tabs.add(page,text=label);pages.append(page)
        wall,peers,lab,logs,review=pages
        wall.columnconfigure(0,weight=33,uniform="wall");wall.columnconfigure(1,weight=37,uniform="wall");wall.columnconfigure(2,weight=30,uniform="wall")
        wall.rowconfigure(0,weight=3);wall.rowconfigure(1,weight=1)
        def panel(parent,row,col,title,span=1):
            box=ttk.Frame(parent,style="Panel.TFrame",padding=(8,6))
            box.grid(row=row,column=col,columnspan=span,sticky="nsew",padx=3,pady=3)
            tk.Label(box,text=title,fg=MUTED,bg=PANEL,font=("Bahnschrift",10,"bold"),anchor="w").pack(fill="x",pady=(0,5))
            return box
        left=panel(wall,0,0,"TIMING  /  CLASSIFICATION");center=panel(wall,0,1,"CIRCUIT  /  MEASURED POSITIONS")
        right=panel(wall,0,2,"STRATEGY  /  MANAGED CAR")
        lower=panel(wall,1,0,"PIT WINDOWS  /  COMMON LAP AXIS",2);feed=panel(wall,1,2,"RACE ENGINEER")
        self.map=tk.Canvas(center,height=170,bg="#111c1a",highlightthickness=0);self.map.pack(fill="both",expand=True)
        self.tower=table(left,["P","Driver","Gap","Last","Set","Age","Pit"],[25,48,47,54,44,31,32],15)
        self.tower.bind("<<TreeviewSelect>>",lambda e:self.driver_detail())
        self.tower_detail=tk.StringVar();ttk.Label(left,textvariable=self.tower_detail,style="Note.TLabel",wraplength=330).pack(fill="x",pady=3)
        self.gapplot=chart(center,70)
        self.signal=tk.StringVar();tk.Label(right,textvariable=self.signal,anchor="w",font=("Bahnschrift SemiBold",14),wraplength=350,justify="left",fg=GREEN,bg=PANEL).pack(fill="x")
        self.head=tk.StringVar();ttk.Label(right,textvariable=self.head,style="Note.TLabel",wraplength=330).pack(fill="x",pady=4)
        self.pace=chart(right,70);self.cost=chart(right,68)
        self.plans=table(right,["Plan","Mean s","Δ ref","P10","P90","Regret"],[48,54,45,44,44,46],3)
        self.forkbtn=ttk.Button(right,text="Lock analyst fork",command=self.lock_fork);self.forkbtn.pack(anchor="w",pady=2,before=self.plans.master)
        self.miniwindows=tk.Canvas(lower,height=90,bg=PANEL,highlightthickness=0);self.miniwindows.pack(fill="both",expand=True)
        self.feedbox=text_area(feed,6)
        self.peertable=table(peers,["Driver","Set / age","Last valid L","Est age s","Gap to lead s","Relative s","Window","Pace s","Plan P10–90 s","Support","State"],[55,104,70,64,85,75,100,62,115,70,110],9)
        self.windows=chart(peers,220);self.opponents=text_area(peers,4)
        controls=ttk.Frame(lab);controls.pack(fill="x");self.vars={}
        for i,(key,label,vals,initial) in enumerate([
            ("action","Rival action",["Rival stays out","Cover next entry"],"Rival stays out"),
            ("newcompound","New set",["AUTO","SOFT","MEDIUM","HARD","INTERMEDIATE","WET"],"AUTO"),
            ("advantage","Fresh gain · s",["0","1.5","3","5"],"1.5"),("loss","Pit total · s",["18","23","28","35"],"23"),
            ("tolerance","Window margin · s",["0","1","2","4"],"1"),("finish","Allow no stop",["No","Yes"],"Yes"),
            ("inventory","Replacement available",["Yes","No"],"Yes")]):
            box=ttk.Frame(controls);box.pack(side="left",padx=4);ttk.Label(box,text=label).pack(anchor="w")
            v=ttk.Combobox(box,values=vals,state="readonly",width=16 if i==0 else 10);v.set(initial);v.pack();self.vars[key]=v
        self.short=tk.BooleanVar(value=False)
        ttk.Checkbutton(lab,text="Allow assumed pace scenario for 1–4 compatible laps (preview only)",variable=self.short).pack(anchor="w",pady=4)
        self.previewbtn=ttk.Button(lab,text="Compare at recorded origin",command=self.preview);self.previewbtn.pack(anchor="w",pady=6)
        self.labchart=chart(lab,170);self.labtext=text_area(lab)
        hf=ttk.Frame(logs);hf.pack(fill="x");ttk.Label(hf,text="COMMITTED DECISIONS",foreground=GREEN).pack(side="left")
        self.hfilter=ttk.Combobox(hf,values=["All origins","Signal changes","Supported only","Abstentions"],state="readonly",width=18);self.hfilter.current(0);self.hfilter.pack(side="right")
        self.hfilter.bind("<<ComboboxSelected>>",lambda e:self.redraw())
        self.histline=chart(logs,62)
        self.history=table(logs,["Lap","Time","Signal","Window","Options"],[65,115,260,195,80],9)
        ttk.Button(logs,text="Open saved replay journal…",command=self.open_saved).pack(anchor="w",pady=3)
        self.history.bind("<<TreeviewSelect>>",lambda e:self.inspect())
        self.detail=text_area(logs,12)
        self.scoreline=tk.StringVar();tk.Label(review,textvariable=self.scoreline,bg=BG,fg=GREEN,font=("Bahnschrift",18),anchor="w").pack(fill="x",pady=7)
        self.reviewchart=chart(review,210);self.tyretimeline=chart(review,86);reviewbody=ttk.Frame(review);reviewbody.pack(fill="both",expand=True)
        scroll=ttk.Scrollbar(reviewbody);scroll.pack(side="right",fill="y")
        self.reviewtext=text_area(reviewbody);scroll.configure(command=self.reviewtext.yview);self.reviewtext.configure(yscrollcommand=scroll.set)
        from pitwall_crew import CrewDesk
        self.crewdesk=CrewDesk(self,lab,review)
        from pitdesk import PitDesk
        self.intel=PitDesk(self)
        quick=ttk.Frame(right,style="Panel.TFrame")
        quick.pack(fill="x",before=self.plans.master)
        ttk.Button(quick,text="Pit intelligence  →",style="Go.TButton",command=lambda:self.tabs.select(self.intel.page)).pack(side="right")
        self.forkbtn.pack_forget()
        self.forkbtn.pack(in_=quick,side="left")
        self.restart(True);root.protocol("WM_DELETE_WINDOW",self.close)
        self.tabs.bind("<<NotebookTabChanged>>",lambda e:self.root.after_idle(self.redraw))
    def redraw(self):
        if hasattr(self,"s") and not self.job and self.root.winfo_exists():self.show()
    def restart(self,loadrace=False):
        if self.job:return
        self.playing=False;self.failed=False
        if loadrace or not hasattr(self,"archive"):
            sid=list(CATALOG)[self.race.current()]
            self.cancel.clear()
            self.load_progress="Loading "+CATALOG[sid][0]
            def work():
                restore(sid,self.repo or BASE,self.cancel,lambda note:setattr(self,"load_progress",note))
                if self.cancel.is_set():raise InterruptedError("Loading cancelled")
                self.load_progress="Checking lap timing and loading measured positions"
                archive=Archive(sid,self.repo)
                telemetry=Telemetry(sid,self.repo or BASE,archive.utc_origin,archive.start_clock)
                if self.cancel.is_set():raise InterruptedError("Loading cancelled")
                return archive,telemetry
            self.submit(work,"load")
            return
        self.begin_replay()
    def begin_replay(self):
        if hasattr(self,"s"):self.s.journal.con.close()
        self.s=Session(self.archive,self.drivers[self.driver.current()],self.logdir);self.finished=None
        self.s.clock.advance(float("inf"),self.s.consume,lambda g:any(k=="session_status" and v["Status"]=="Started" for k,v in g))
        self.lab_seen=None
        self.hfilter.current(0);self.short.set(False)
        self.tower.selection_remove(*self.tower.selection())
        desk=self.crewdesk
        for box in (desk.mode,desk.manual,desk.policy,desk.worlds,desk.challenger,desk.conditions):box.current(0)
        desk.grid_note.set("Field scenarios use the latest supported origin.")
        self.reviewchart.delete("all")
        self.history.delete(*self.history.get_children());put(self.detail,"Select a committed decision to inspect its inputs and alternatives.")
        put(self.labtext,"Choose an origin in replay, then compare assumptions. Preview leaves the committed decision intact.")
        self.labchart.delete("all");self.tabs.select(0);self.show()
    def pause(self):
        self.playing=False;self.cancel.set()
    def play(self):
        if self.failed or self.job or self.s.clock.complete:return
        self.playing=True;self.tick()
    def tick(self):
        if self.playing and not self.job:
            elapsed=.25*int(self.speed.get()[:-1])
            self.submit(lambda:self.s.advance(elapsed),"clock")
    def command(self,kind):
        if self.job or self.failed:return
        self.playing=False
        self.cancel.clear()
        def work():
            if kind=="step":self.s.step()
            elif kind=="window":
                while not self.s.clock.complete and not self.cancel.is_set():
                    self.s.step()
                    if self.s.record and self.s.record["rows"]:break
            else:self.s.clock.advance(float("inf"),self.s.consume,lambda g:self.cancel.is_set())
        self.submit(work,kind)
    def submit(self,fn,kind):
        if kind=="load":
            self.progress.configure(mode="indeterminate",maximum=100)
            self.progress.start(20)
        self.status.set("Processing chronological events…" if kind!="preview" else "Comparing origin-only scenarios…")
        for w in [self.race,self.driver,*self.buttons.values(),self.previewbtn]:w.configure(state="disabled")
        self.buttons["Pause"].configure(state="normal")
        self.job=self.pool.submit(fn);self.root.after(30,lambda:self.poll(kind))
    def poll(self,kind):
        if not self.job.done():
            if kind=="load":self.status.set(self.load_progress+" · Pause cancels")
            self.root.after(30,lambda:self.poll(kind));return
        future=self.job;self.job=None
        if kind=="load":
            self.progress.stop();self.progress.configure(mode="determinate")
        for w in [self.race,self.driver]:w.configure(state="readonly")
        for w in [*self.buttons.values(),self.previewbtn]:w.configure(state="normal")
        try:
            result=future.result()
            if kind=="load":
                self.archive,self.telemetry=result
                self.drivers=sorted(self.archive.roster,key=lambda d:self.archive.roster[d][0])
                self.driver.configure(values=[self.archive.roster[d][0]+"  #"+d for d in self.drivers])
                self.driver.current(self.drivers.index("4") if "4" in self.drivers else 0)
                self.race.configure(values=[f"{i:02}. {v[0]} · {event_status(sid,self.repo or BASE)}" for i,(sid,v) in enumerate(CATALOG.items(),1)])
                self.race.current(list(CATALOG).index(self.archive.session))
                self.begin_replay()
            elif kind=="preview":self.draw_preview(result)
            elif kind=="grid":self.crewdesk.grid_result(result)
            elif kind=="review":self.finished=result
            self.show()
        except Exception as exc:
            self.playing=False;self.failed=True
            if kind=="load" and isinstance(exc,(ValueError,FileNotFoundError)):
                idx=self.race.current()
                labels=list(self.race["values"])
                labels[idx]=labels[idx].rsplit(" · ",1)[0]+" · Unsupported"
                self.race.configure(values=labels);self.race.current(idx)
            if kind=="load" and hasattr(self,"s"):
                self.race.current(list(CATALOG).index(self.s.field.session))
                self.failed=False
                self.show()
            self.status.set("Replay stopped · "+str(exc));return
        if self.s.clock.complete:self.playing=False
        if self.playing:self.root.after(250,self.tick)
    def preview(self):
        if self.job or self.failed or not self.s.record:return
        self.pause();p=dict(self.s.params);i=dict(self.s.interaction)
        for k,w in self.vars.items():
            v=w.get()
            if k=="action":i[k]=v
            elif k in ("inventory","finish"):p[k]=v=="Yes"
            elif k=="newcompound":p[k]=v
            else:p[k]=float(v)
        p.update(self.crewdesk.settings());p["pitmode"]="scenario";short=self.short.get();rec=self.s.record if short else self.s.preview_origin
        self.submit(lambda:self.s.preview(p,i,short,rec),"preview")
    def lock_fork(self):
        if self.job or self.failed:return
        self.pause();chosen=self.plans.selection()
        if not chosen:self.status.set("Select a feasible plan, then lock its fork at the current crossing.");return
        if self.s.journal.read_fork():self.status.set("This replay already has a locked analyst fork.");return
        try:self.s.fork(int(chosen[0]))
        except ValueError as e:self.status.set(str(e));return
        self.status.set("Analyst fork committed before the next event. Review opens at race end.")
    def draw_preview(self,r):
        plot(self.labchart,[(GREEN,[(x["lap"],x["regret"]) for x in r["rows"] if x["lap"]])],f"L{r['origin']['lap']}   /   scenario regret · {r.get('pit_summary',{}).get('worlds','—')} draws")
        lines=[r["recommendation"]+"  /  "+windows(r["window"]),r["reason"],"Plan                 Mean       P10       P90    Δ vs ref    Regret"]
        for x in r["rows"]:lines.append(f"{plan(x):16}  {x['mean']:8.2f}  {x['quantiles'][0]:8.2f}  {x['quantiles'][2]:8.2f}  {x['delta']:+9.2f}  {x['regret']:8.2f}")
        if r.get("compounds"):
            lines.insert(0,f"L{r['origin']['lap']}  /  COMPOUND SCENARIOS    ·    rain {r['model']['rain']}    ·    track {num(r['model']['temperature'])} °C")
            lines[1:1]=[f"{c:<14}  L{a['lap']:02}   {a['mean']:.1f} s   ·   relative pace {a['basis'][0]:+.2f} ± {a['basis'][1]:.2f} s   ·   {a['basis'][2]}" for c,a in r["compounds"].items()]
            shared=r["context"]["shared"]
            lines.insert(1,f"Shared pace change {num(shared,3)} s/lap from {r['model']['peers']} other drivers · net slope {r['model']['own']:+.3f} s/lap.")
            if r.get("two_stop"):
                z=r["two_stop"];lines.insert(2,f"Two replacement sets · {z['stops']} · P10/50/90 "+ " / ".join(num(q) for q in z["quantiles"])+" s")
        if r.get('strategy'):
            a=r['strategy']
            lines[:0]=[f"Mean {a['mean']}   /   risk {a['risk']}   /   position {a['protect']}   /   robust {a['robust']}",
                f"{a['quality']}   ·   best continuation per first entry. See Pit stop intelligence for alternatives."]
        put(self.labtext,"\n".join(lines))
    def driver_detail(self):
        if self.job:return
        ids=self.tower.selection();d=ids[0] if ids else self.s.driver
        r=next((r for r in self.fieldrows if r["d"]==d),{})
        sec=" / ".join(num(v,3) for v in r.get("sectors",[None]*3))
        self.tower_detail.set(f"{r.get('code','—')}  ·  {r.get('team','—')}  ·  S1 / S2 / S3   {sec} s   ·   {r.get('status','—')}   ·   {r.get('laps_back','—')} crossing lap(s) behind. P* is last observed position.")
    def inspect(self):
        ids=self.history.selection()
        if not ids:return
        r=self.s.records[int(ids[0])];o=r["origin"]
        lines=[f"L{o['lap']}  /  {r['recommendation']}  /  {windows(r['window'])}",r["reason"],
            f"Source row {o['source_row']}  ·  session {o['stamp']:.3f} s  ·  {len(o['history'])} compatible laps  ·  seed {r['seed']}",
            f"Observed {o['compound']}, age {o['age']}, stint {o['stint']}, rain {o['rain']}.  Model {r['version']}.",
            "Scenarios: "+json.dumps(r["interaction"]), "Model inputs: "+json.dumps(r["assumptions"]), "Plans (paired against recorded reference):"]
        lines.extend(f"{plan(x)}   mean {x['mean']:.2f}s   P10–P90 {x['quantiles'][0]:.2f}–{x['quantiles'][2]:.2f}   P(faster) {x['prob']:.1%}   Δ MCSE {x['mcse']:.3f}s" for x in r["rows"])
        put(self.detail,"\n".join(lines))
    def open_saved(self):
        if self.job or not hasattr(self,"s") or (self.s.records and not self.s.clock.complete):
            self.status.set("Finish or restart the active replay before entering saved-run review.");return
        self.pause()
        path=filedialog.askopenfilename(initialdir=self.s.journal.path.parent,filetypes=[("GMG replay journal","*.sqlite")])
        if path:
            from reviewer import show_saved
            try:show_saved(self.root,path)
            except Exception as e:messagebox.showerror("Cannot verify saved replay",str(e))
    def show(self):
        s=self.s;f=s.field;r=s.record;o=r["origin"] if r else {};now=s.clock.now
        self.fieldrows=f.tower();lead=max((q.get("lap",0) for q in self.fieldrows),default=0)
        if s.clock.complete:
            for row in self.fieldrows:row["status"]=final_result(f.session,row["d"])
        rain=s.regime.get("weather_data");weather="RAIN" if rain is True else "NO RAIN" if rain is False else "WX UNKNOWN"
        self.clock.set(f"L{lead:02} / {o.get('distance',self.archive.distance)}    {tm(now)}    {f.track()}   {weather}")
        self.progress.configure(maximum=o.get("distance",self.archive.distance),value=lead)
        rule={"2025-08-R":"Monaco · 3 sets, stint proxy","2025-23-R":"Qatar · 25 laps/set, fresh spares assumed","2025-09-R":"OpenF1 start-aligned · UTC origin unavailable"}.get(f.session,"Inventory and endurance assumed")
        self.status.set(f"{f.session}   /   {len(s.records)} committed origins   /   event-time replay   /   {rule}   •   "+("FINISHED" if s.clock.complete else "PLAYING" if self.playing else "PAUSED"))
        for q in self.fieldrows:
            d=q["d"];m=s.models.get(d,{});tag=q["team"];self.tower.tag_configure(tag,foreground=TEAMS.get(tag,TEXT))
            vals=(q.get("pos"),q["code"],num(q.get("lead")),num(q.get("time"),2),str(q.get("tyre") or "—")[:3],q.get("age"),m.get("visits"))
            lap=f.last.get(d,{})
            if lap.get("is_inlap") or lap.get("is_outlap"):
                vals=(*vals[:-1],"IN" if lap.get("is_inlap") else "OUT")
            if s.clock.complete and q["status"].split(" ")[0] in {"DNF","DNS","DSQ"}:
                vals=(*vals[:-1],q["status"].split(" ")[0])
            vals=["—" if v is None else v for v in vals]
            if self.tower.exists(d):self.tower.item(d,values=vals,tags=(tag,));self.tower.move(d,"","end")
            else:self.tower.insert("","end",iid=d,values=vals,tags=(tag,))
        for d in self.tower.get_children():
            if d not in f.roster:self.tower.delete(d)
        self.driver_detail();diag=(r or {}).get("diagnostics",{});rows=(r or {}).get("rows",[])
        old=bool(rows and not fresh(f,s.driver,s.models.get(s.driver),now))
        title=r["recommendation"] if r else "Awaiting crossing"
        if rows and o.get("lane")!="OPEN" and r["strategy"]["choice"]["entry"]:
            title+=" · CONDITIONAL"
        self.signal.set("ESTIMATE EXPIRED" if old else title)
        txt=(f"{o['code']}   /   L{o['lap']}   /   {o['compound']}   ·   age {o['age']}\n"+r["reason"]) if r else "Step to a completed lap or start the session clock."
        if rows:
            best=r["strategy"]["choice"];q=best["quantiles"]
            pits=[x for x in rows if x["k"]==1];wait=[x for x in rows if x["k"]>1]
            contrast=(f"Box {pits[0]['stops'][0][1]} − wait {pits[0]['mean']-min(x['mean'] for x in wait):+.1f} s" if pits and wait else "Pit / wait pairing unavailable")
            txt+=f"\nOrigin surface · {windows(r['window'])}  {r['strategy']['choice']['compound']}\n{contrast}   ·   P10–90 {q[0]:.0f}–{q[2]:.0f} s"
            rival=r.get("threat")
            txt+="\n"+(f"{rival['code']}  ·  crossing gap {rival['gap']:+.1f} s" if rival else "Rival gap scenario unavailable")
        self.head.set(("Last recorded estimate · " if old else "")+txt)
        hist=o.get("history",[]);fit=diag.get("level");trend=diag.get("trend")
        plot(self.pace,[(TEXT,[(h[0],h[2]) for h in hist]),(GREEN,[] if fit is None else [(h[0],fit+trend*(h[1]-o["age"])) for h in hist])],f"STINT  /  L{o.get('lap','—')}   ·   {len(hist)} comparable laps")
        plot(self.cost,[(GREEN,[(x["lap"],x["regret"]) for x in rows if x["lap"]])],f"REGRET  /  L{o.get('lap','—')}   ·   {(r or {}).get('pit_summary',{}).get('worlds','—')} draws")
        plot(self.gapplot,[(GOLD,[(e["origin"]["lap"],abs(e["threat"]["gap"]) if e.get("threat") else None) for e in s.records])],f"GAP   /   L{o.get('lap','—')}   ·   nearest rival at shared line")
        self.plans.delete(*self.plans.get_children())
        for x in rows:self.plans.insert("","end",iid=str(x["k"]),values=(x.get("label",plan(x)),num(x["mean"]),num(x["delta"]),num(x["quantiles"][0]),num(x["quantiles"][2]),num(x["regret"])))
        self.peertable.delete(*self.peertable.get_children())
        for q in self.fieldrows:
            d=q["d"];m=s.models.get(d,{});valid=fresh(f,d,m,now)
            rel=m["level"]-fit if valid and fit is not None and not old else None
            valid_time=m.get("last_supported_time")
            band=min(m["rows"],key=lambda x:x["mean"])["quantiles"] if valid else None
            self.peertable.insert("","end",values=(q["code"],str(q.get("tyre","—"))+" / "+num(q.get("age"),0),m.get("last_supported") or "—",num(now-valid_time) if valid_time is not None else "—",num(q.get("lead")),num(rel,2),windows(m.get("window",[])) if valid else "—",num(m.get("level")) if valid else "—",f"{band[0]:.0f}–{band[2]:.0f}" if band else "—",str(m.get("n",0))+" laps","CURRENT" if valid else "STALE" if m.get("rows") else "UNSUPPORTED"))
        self.draw_windows();self.draw_map()
        messages=f.feeds["race_control_messages"]["rows"][-12:]
        latest=s.feed[-12:]+[(m["Time"],"Race control",m["Message"]) for m in messages if m["Message"]]
        put(self.feedbox,"\n".join(f"{tm(t)}   {note}\n               {src}" for t,src,note in reversed(sorted(latest,key=lambda z:z[0])[-12:])) or "Waiting for a released timing event.")
        lines=[f"Origin L{o.get('lap','—')}   ·   favorable windows assume available sets and endurance. Source cutoff is each driver's last crossing."]
        for a in (r or {}).get("scenarios",[]):lines.append(f"{a['action']}    {windows(a['window'])}    /    near-entry traffic & queue {a['cost_s']:.1f} s")
        for label,value in (r or {}).get("exchange",{}).items():lines.append(f"{label}   /   conditional lead at L{o['lap']+3}: {value:+.2f} s")
        put(self.opponents,"\n".join(lines))
        selected=self.history.selection();self.history.delete(*self.history.get_children())
        prev=None;changes=[]
        for i,e in enumerate(s.records):
            sig=e["recommendation"];changed=sig!=prev;prev=sig;mode=self.hfilter.get()
            if changed:changes.append((e["origin"]["lap"],sig))
            if mode=="Signal changes" and not changed or mode=="Supported only" and not e["rows"] or mode=="Abstentions" and e["rows"]:continue
            self.history.insert("","end",iid=str(i),values=(e["origin"]["lap"],tm(e["origin"]["stamp"]),("◆  " if changed else "")+sig,windows(e["window"]),len(e["rows"])))
        if selected and self.history.exists(selected[0]):self.history.selection_set(selected[0])
        elif self.history.get_children():self.history.selection_set(self.history.get_children()[-1]);self.inspect()
        self.histline.delete("all");ww=max(300,self.histline.winfo_width())
        self.histline.create_text(10,10,anchor="w",text="SIGNAL CHANGES   /   committed at crossing",fill=MUTED)
        for lap,sig in changes:
            xx=16+(ww-40)*lap/self.archive.distance;co=GOLD if "INSUFFICIENT" in sig else GREEN
            self.histline.create_line(xx,24,xx,43,fill=co,width=2);self.histline.create_text(xx,52,text=str(lap),fill=co,font=("Consolas",8))
        if self.tabs.index("current")==2 and getattr(self,"lab_seen",None)!=(id(s),len(s.records)):
            self.lab_seen=(id(s),len(s.records))
            if s.preview_origin:
                rec=s.preview_origin
                for key,control in self.vars.items():
                    value=rec["interaction"]["action"] if key=="action" else rec["assumptions"][key]
                    control.set(("Yes" if value else "No") if isinstance(value,bool) else value)
                self.draw_preview(rec)
        self.crewdesk.refresh(s)
        self.intel.refresh(s)
        if s.clock.complete and self.finished is None and not self.job and not self.failed:
            self.cancel.clear()
            self.submit(lambda:s.review(self.cancel),"review")
        self.draw_review()
    def draw_map(self):
        c=self.map;c.delete("all");w=max(180,c.winfo_width());h=max(100,c.winfo_height())
        dots,trail,car=self.telemetry.at(self.s.clock.now,self.s.driver)
        points=[p[1:] for p in trail]+list(dots.values())
        c.create_text(10,8,text="TRACK POSITION   /   last released measurements",fill=MUTED,anchor="nw")
        if not points:
            label="Measured position feed or UTC alignment unavailable" if "position_data" in self.telemetry.missing else "Awaiting measured coordinates"
            c.create_text(w/2,h/2,text=label,fill=MUTED);return
        xs,ys=zip(*points);x0,x1=min(xs),max(xs);y0,y1=min(ys),max(ys)
        scale=min((w-50)/max(1,x1-x0),(h-44)/max(1,y1-y0))
        def xy(x,y):return w/2+(x-(x0+x1)/2)*scale,h/2+9-(y-(y0+y1)/2)*scale
        prev=None
        for t,x,y in trail:
            point=xy(x,y)
            if prev and t-prev[0]<3:c.create_line(*prev[1],*point,fill="#64796e",width=2)
            prev=t,point
        for d,p in dots.items():
            x,y=xy(*p);col=TEAMS.get(self.archive.roster.get(d,("",""))[1],MUTED)
            c.create_oval(x-3,y-3,x+3,y+3,fill=col,outline=TEXT if d==self.s.driver else col)
            c.create_text(x+6,y-5,anchor="w",text=self.archive.roster.get(d,(d,))[0],fill=TEXT if d==self.s.driver else col,font=("Consolas",8))
            if d==self.s.driver:c.create_oval(x-7,y-7,x+7,y+7,outline=GREEN,width=2)
        if car:c.create_text(w-8,h-6,anchor="se",fill=GREEN,text=f"{car[0]} km/h   G{car[1]}   {car[2]}% throttle")
    def draw_windows(self):
        s=self.s;f=s.field;n=(s.record or {}).get("origin",{}).get("lap",0);end=(s.record or {}).get("origin",{}).get("distance",self.archive.distance)
        for c in (self.windows,self.miniwindows):
            c.delete("all");width=max(320,c.winfo_width());h=max(80,c.winfo_height());x0=61;scale=(width-x0-20)/end
            current=[(d,m) for d,m in s.models.items() if fresh(f,d,m,s.clock.now)]
            if c is self.miniwindows:
                current=sorted(current,key=lambda pair:(pair[0]!=s.driver,not bool(pair[1]["window"])))[:6]
            top=20;step=max(5,min(16,(h-35)/max(1,len(current))))
            for l in range(10,end+1,10):
                x=x0+l*scale;c.create_line(x,15,x,h-15,fill="#30403a");c.create_text(x,8,text=str(l),fill=MUTED,font=("Consolas",8))
            for i,(d,m) in enumerate(current):
                y=top+step*i;co=TEAMS.get(f.roster[d][1],GREEN)
                if step>=9:c.create_text(4,y,text=f.roster[d][0],anchor="w",fill=co,font=("Consolas",8))
                for a,b in m["window"]:c.create_line(x0+a*scale,y,x0+(b+.5)*scale,y,fill=co,width=max(2,min(6,int(step)-2)))
                if not m["window"]:c.create_text(width-14,y,text="•",fill=co)
            if not current:c.create_text(x0+10,top+15,anchor="w",text="No current supported window",fill=MUTED)
            xx=x0+n*scale;c.create_line(xx,15,xx,h-5,fill=GREEN,dash=(2,2))
            for st in (s.record or {}).get("origin",{}).get("stints",[]):
                c.create_line(x0+st["start"]*scale,h-6,x0+(st["end"]+.5)*scale,h-6,fill=TYRES.get(st["compound"],TEXT),width=5)
    def draw_review(self):
        strip=self.tyretimeline;strip.delete("all");s=self.s
        if not self.finished:
            self.scoreline.set("Post-race comparison  /  awaiting finish")
            self.reviewchart.delete("all");b=s.branch
            if b:
                past=[e for e in b["events"] if b["origin_stamp"]+e["elapsed"]<=s.clock.now]
                put(self.reviewtext,f"Ex-ante branch fixed at L{b['origin_lap']}. Replanning occurs at every simulated crossing.\n"+
                    (f"Representative world at L{past[-1]['lap']} · {past[-1]['compound']} · age {past[-1]['age']}. Executed stops: "+str([e["lap"] for e in past if e["executed"]]) if past else "First simulated crossing pending."))
            else:put(self.reviewtext,"The first supported decision starts an independent simulation. Historical pit actions enter the paired evaluator only at replay completion.")
            return
        v=self.finished;b=v["branch"];a=v["actual"];paired=v["matched"]
        self.scoreline.set(f"{v['official']}    /    "+("Single-car paired strategy comparison" if paired["status"]=="PAIRED" else "Matched strategy contrast unavailable"))
        if not b:put(self.reviewtext,"No supported ex-ante origin. "+paired["reason"]);return
        n=b["origin_lap"];end=b["model"]["distance"];q=b["quantiles"][-1];W=max(320,strip.winfo_width())
        lines=[f"Single car   /   Observed elapsed   {num(v['observed_s'])} s      /      Ex-ante GMG P10 · median · P90   "+"  /  ".join(num(x) for x in q)+" s",
            f"Common start L{n} at {b['origin_stamp']:.3f} session seconds. Distance L{end}. Observed entries {paired.get('actual_stops',v['observed_pits'])}. Representative simulated entries "+str([(e["lap"],e["executed"]) for e in b["events"] if e["executed"]])+".",
            "Observed and ex-ante elapsed are presented separately. Any raw difference includes conditions and interruption time."]
        if paired["status"]=="PAIRED":
            for name,x in paired["scenarios"].items():lines.append(f"{name}   ·   GMG minus observed policy, mean {x['mean']:+.2f} s · N={paired['worlds']} · MCSE {x['mcse']:.3f} s · P10/50/90 "+" / ".join(num(z) for z in x["quantiles"])+" s")
        else:
            lines.append("Matched contrast unavailable. "+paired["reason"])
        if v["analyst"]:lines.append("Separately locked analyst plan: "+str(v["analyst"]["fork"]["stop"])+" · "+v["analyst"]["fork"]["compound"])
        lines.append("Conditional paired contrasts do not identify causal savings or a finishing position. "+paired.get("environment_note",""))
        from pitdesk import review_plot
        review_plot(self.reviewchart,strip,v,TYRES)
        lines=self.crewdesk.review_lines(v)+lines
        put(self.reviewtext,"\n\n".join(lines))
    def close(self):
        self.playing=False
        self.cancel.set()
        if self.job and not self.job.done():
            self.root.after(60,self.close);return
        self.pool.shutdown(wait=True)
        if hasattr(self,"s"):self.s.journal.con.close()
        self.root.destroy()

def plan(r):return r["label"] if "label" in r else "No stop" if r["lap"] is None else ("Now · " if r["k"]==1 else "")+f"L{r['lap']}"
if __name__=="__main__":
    root=tk.Tk();PitWall(root);root.mainloop()

