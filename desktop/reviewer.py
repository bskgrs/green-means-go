"""Independent read-only viewer for current or completed local replay journals."""
import hashlib,json,sqlite3,tkinter as tk
from pathlib import Path
from tkinter import ttk
from journal import encoded

def read_saved(path):
    db=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)
    try:
        chain="0"*64;records=[];digests=set()
        for i,t,d,n,body,prev,h in db.execute("SELECT * FROM decisions ORDER BY seq"):
            r=json.loads(body);o=r["origin"]
            if i!=len(records)+1 or (t,d,n)!=(o["stamp"],o["driver"],o["lap"]) or prev!=chain or hashlib.sha256((prev+body).encode()).hexdigest()!=h:raise ValueError("Invalid decision chain")
            if records and t<records[-1]["origin"]["stamp"]:raise ValueError("Time reversal")
            records.append(r);digests.add(h);chain=h
        fork=db.execute("SELECT origin_digest,payload,digest FROM fork").fetchone()
        if fork and (fork[0] not in digests or hashlib.sha256((fork[0]+fork[1]).encode()).hexdigest()!=fork[2]):raise ValueError("Invalid analyst fork")
        seal=db.execute("SELECT head,count,payload,digest FROM completion").fetchone()
        if seal and (seal[0]!=chain or seal[1]!=len(records) or hashlib.sha256((chain+seal[2]).encode()).hexdigest()!=seal[3]):raise ValueError("Invalid final review binding")
        return records,json.loads(seal[2]) if seal else None
    finally:db.close()

def show_saved(parent,path):
    records,summary=read_saved(path)
    win=tk.Toplevel(parent);win.title("GMG · Recorded replay review");win.geometry("890x670");win.transient(parent);win.grab_set()
    tk.Label(win,text="COMPLETED REPLAY" if summary else "INCOMPLETE REPLAY",bg="#192221",fg="#77e5aa",font=("Segoe UI",14),pady=6).pack(fill="x")
    picker=ttk.Combobox(win,state="readonly",values=["Session summary"]+[f"L{r['origin']['lap']}  ·  {r['recommendation']}" for r in records]);picker.pack(fill="x");picker.current(0)
    out=tk.Text(win,wrap="word",bg="#151e1a",fg="#e4ece8",font=("Consolas",10));out.pack(fill="both",expand=True)
    def draw(*args):
        i=picker.current()
        if i:value=records[i-1]
        else:value=summary or dict(status="INCOMPLETE",decisions=len(records))
        out.configure(state="normal");out.delete("1.0","end");out.insert("1.0",json.dumps(value,indent=2,ensure_ascii=False));out.configure(state="disabled")
    picker.bind("<<ComboboxSelected>>",draw);draw()

