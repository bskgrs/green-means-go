"""Exercise native Tk widgets and the installed application paths without a web stack."""
import json,sys,tempfile,time,tkinter as tk
from pathlib import Path
from app import PitWall,BASE
from test_desktop import REPO
def capture_client(root):
    """Render the native Tk client into a private device context, including child controls."""
    import ctypes as ct
    import struct
    from ctypes import wintypes as wt
    from PIL import Image,ImageGrab
    user,gdi=ct.windll.user32,ct.windll.gdi32
    def api(lib,name,args,result):
        fn=getattr(lib,name);fn.argtypes=args;fn.restype=result;return fn
    handle=wt.HANDLE;integer=ct.c_int
    hwnd=root.winfo_id()
    wrapper=api(user,"GetAncestor",[handle,wt.UINT],handle)(hwnd,2)
    restore=api(user,"ShowWindow",[handle,integer],wt.BOOL)
    if api(user,"IsIconic",[handle],wt.BOOL)(wrapper):restore(wrapper,9)
    root.deiconify();root.lift();root.update()
    width,height=root.winfo_width(),root.winfo_height()
    def visible(im):
        body=im.crop((0,im.height//3,im.width,im.height))
        histogram=body.convert("L").histogram()
        return sum(histogram[15:65])>body.width*body.height//4 and sum(histogram[100:])>500
    getdc=api(user,"GetDC",[handle],handle)
    releasedc=api(user,"ReleaseDC",[handle,handle],integer)
    createdc=api(gdi,"CreateCompatibleDC",[handle],handle)
    createbitmap=api(gdi,"CreateCompatibleBitmap",[handle,integer,integer],handle)
    select=api(gdi,"SelectObject",[handle,handle],handle)
    printwindow=api(user,"PrintWindow",[handle,handle,wt.UINT],wt.BOOL)
    readbits=api(gdi,"GetDIBits",[handle,handle,wt.UINT,wt.UINT,ct.c_void_p,ct.c_void_p,wt.UINT],integer)
    delete=api(gdi,"DeleteObject",[handle],wt.BOOL)
    deletedc=api(gdi,"DeleteDC",[handle],wt.BOOL)
    src=getdc(hwnd);mem=createdc(src);bitmap=createbitmap(src,width,height)
    prev=select(mem,bitmap)
    try:
        header=ct.create_string_buffer(struct.pack("<IiiHHIIiiII",40,width,-height,1,32,0,width*height*4,0,0,0,0))
        pixels=ct.create_string_buffer(width*height*4)
        rendered=printwindow(hwnd,mem,3)
        select(mem,prev)
        if rendered and readbits(src,bitmap,0,height,pixels,header,0)==height:
            im=Image.frombytes("RGB",(width,height),pixels.raw,"raw","BGRX")
            lo,hi=im.convert("L").getextrema()
            if hi-lo>80 and visible(im):return im
    finally:
        select(mem,prev);delete(bitmap);deletedc(mem);releasedc(hwnd,src)
    root.lift();root.update()
    im=ImageGrab.grab(window=hwnd)
    if not visible(im):raise AssertionError("Desktop did not expose the application content")
    return im

def verify(folder,outputs=None):
    root=tk.Tk();root.title("GMG verification")
    ui=PitWall(root,REPO,folder);checks=[]
    def ok(name,condition):
        if not condition:raise AssertionError(name)
        checks.append(name)
    def wait():
        end=time.monotonic()+240
        while ui.job and time.monotonic()<end:root.update();time.sleep(.02)
        root.update()
        if ui.job or ui.failed:raise RuntimeError(ui.status.get())
    def photo(index,name):
        if outputs is None:return
        ui.tabs.select(index);root.update();ui.show();root.update()
        if index==2:
            ui.previewbtn.invoke();wait()
        if index==3:
            ui.hfilter.set("Signal changes");ui.show();ui.history.selection_set(ui.history.get_children()[-1]);ui.inspect();root.update()
        image=capture_client(root)
        if image.convert("L").getextrema()[1]-image.convert("L").getextrema()[0]<30:raise AssertionError("Blank native screenshot")
        image.save(outputs/(name+".png"))
    try:
        root.update();wait();ok("Native timing tower and 24 race choices",len(ui.tower.get_children())==20 and len(ui.race["values"])==24)
        ui.buttons["Start"].invoke();wait();ui.buttons["Pause"].invoke();ok("Pause stops replay",not ui.playing)
        ui.buttons["Step lap"].invoke();wait();ok("Step records a confirmed origin",len(ui.s.records)>0)
        ui.buttons["Next window"].invoke();wait();ok("Feasible alternatives",len(ui.plans.get_children())>1)
        ui.plans.selection_set("1");ui.forkbtn.invoke();ok("Pre-release fork saved",ui.s.journal.read_fork()["fork"]["k"]==1)
        ui.tabs.select(2);ui.vars["advantage"].set("5");ui.previewbtn.invoke();wait()
        ok("Native what-if comparison",len(ui.labchart.find_all())>2 and "Mean" in ui.labtext.get("1.0","end"))
        ui.tabs.select(3);ui.history.selection_set(str(len(ui.s.records)-1));ui.inspect()
        ok("Committed record inspection","Source row" in ui.detail.get("1.0","end"))
        ui.tabs.select(0);root.update();ok("Measured map and speed",len(ui.map.find_all())>5)
        if outputs is not None:
            ui.submit(lambda:ui.s.clock.advance(float("inf"),ui.s.consume,lambda _:bool(ui.s.record and ui.s.record["origin"]["lap"]==32)),"step");wait()
            for i,name in enumerate(("pit-wall","competitor-windows","strategy-lab","decision-history")):photo(i,name)
            photo(5,"pit-crew")
            photo(7,"pit-intelligence")
            ok("Pit intelligence reads current intervention",len(ui.intel.grids[0].get_children())>0 and "L32" in ui.intel.header.get())
            table=ui.intel.grids[0]
            ok("Revisit versus finish",table.exists('wait') and any('Finish' in table.item(q,'values')[0] for q in table.get_children()))
            ok("Separate time and risk rankings","Downside" in ui.intel.details.get("1.0","end"))
            ui.intel.mode.select(3);root.update()
            ok("Age chart renders observations",any(ui.intel.curves.type(q)=="oval" for q in ui.intel.curves.find_all()))
            photo(7,"tyre-evidence")
            ui.intel.mode.select(1);root.update()
            ok("Rival panel",ui.intel.mode.index("current")==1)
            ui.intel.mode.select(2);root.update()
            ok("Weather paths available",len(ui.intel.grids[2].get_children())>0)
            ui.intel.mode.select(0)
            desk=ui.crewdesk
            ok("Pit crew sample and circuit breakdown","71 stops" in desk.sub.get() and "pit loss" in desk.loss.get())
            ui.tabs.select(2);root.update();desk.mode.set("Manual service");desk.manual.set("6")
            ui.previewbtn.invoke();wait()
            preview=ui.s.preview(dict(ui.s.params,manual_service=6.,service_mode="Manual service"),ui.s.interaction)
            ok("Manual service changes actual sampled cost",preview["pit_summary"]["stationary"]==[6.,6.,6.])
            desk.policy.set("Cover undercut");desk.runbtn.invoke();wait()
            ok("Grid control runs paired field alternatives",desk.output["policy"]=="Cover undercut" and desk.output["supported"]>1 and desk.output["paired"]>0)
            photo(6,"grid-simulation")
            grid_demo={k:desk.output[k] for k in ("supported","worlds","paired","mean","mcse","time_band")}
            snapshot={"L32":{k:ui.s.record.get(k) for k in ("window","recommendation","reason","diagnostics")}}
        ui.buttons["Finish replay"].invoke();wait();ui.tabs.select(4);root.update()
        ok("Post-race actual vs GMG",ui.finished["branch"] and ui.finished["matched"]["status"]=="UNAVAILABLE" and "37" in ui.finished["matched"]["reason"] and "gain" not in ui.finished and ui.finished["official"].startswith("P1"))
        ok("Separate analyst fork",ui.finished["analyst"]["fork"]["k"]==1)
        from reviewer import read_saved
        committed,closed=read_saved(ui.s.journal.path)
        ok("Sealed journal reopens after finish",len(committed)==53 and closed["official"]==ui.finished["official"])
        au=dict(decisions=len(ui.s.records),final=ui.finished["official"],pit_laps=ui.finished["observed_pits"],first_fork=ui.finished["branch"]["origin_lap"],head=ui.s.journal.prev,observed_s=ui.finished["observed_s"],ex_ante=ui.finished["branch"]["quantiles"][-1],matched=ui.finished["matched"])
        old=ui.s.journal.path;ui.buttons["Restart"].invoke();ok("Restart preserves prior replay",old.exists() and old!=ui.s.journal.path and not ui.s.records)
        ui.race.current(2);ui.race.event_generate("<<ComboboxSelected>>");root.update();wait();ok("Japan selected",ui.s.field.session=="2025-03-R")
        ui.driver.current(ui.drivers.index("1"));ui.driver.event_generate("<<ComboboxSelected>>");root.update();ok("Managed driver changed",ui.s.driver=="1")
        ui.buttons["Next window"].invoke();wait();ok("Second race supported",ui.s.record["rows"] and ui.s.record["origin"]["driver"]=="1")
        origin=ui.s.record["origin"]["lap"];japan={}
        if outputs is not None:
            ui.driver.current(ui.drivers.index("4"));ui.driver.event_generate("<<ComboboxSelected>>");root.update()
            pulse=[]
            def beat():
                if ui.job:pulse.append(time.monotonic());root.after(100,beat)
            ui.buttons["Finish replay"].invoke();root.after(0,beat);wait()
            ok("Replay worker keeps native event loop active",len(pulse)>1)
            paired=ui.finished["matched"];ok("Complete Japanese schedule compared in common worlds",paired["status"]=="PAIRED" and 21 in paired["actual_stops"])
            # The journal normalizes JSON object keys when it is reopened.
            photo(4,"actual-vs-gmg")
            ok("Shared-axis uncertainty band",any(ui.reviewchart.type(o)=="polygon" for o in ui.reviewchart.find_all()))
            ok("Common and full endpoint disclosure","Full L53" in ui.reviewtext.get("1.0","end"))
            japan=dict(origin=paired["origin"],distance=paired["distance"],scenarios={k:v["quantiles"] for k,v in paired["scenarios"].items()},representative_stops=[e["lap"] for e in ui.finished["branch"]["events"] if e["executed"]],gui_heartbeats=len(pulse))
            japan["grid"]={k:{field:x.get(field) for field in ("status","worlds","paired","supported","mean","mcse","quantiles","excluded_worlds")} for k,x in ui.finished["grid_matched"].items() if isinstance(x,dict)}
            japan["australia_grid_lab"]=grid_demo
        for index in (3,7,11,22,12,15):
            ui.race.current(index);ui.race.event_generate("<<ComboboxSelected>>");root.update();wait()
            sid=f"2025-{index+1:02}-R"
            ok("Switch/reset "+sid,ui.s.field.session==sid and not ui.s.records and ui.crewdesk.output is None)
            ui.buttons["Next window"].invoke();wait()
            ok("Strategy evidence or explicit abstention "+sid,ui.s.record is not None and bool(ui.s.record.get("reason")))
            ui.tabs.select(ui.crewdesk.page);ui.show();root.update()
            ok("Crew and timing roster "+sid,bool(ui.crewdesk.head.get()) and len(ui.s.field.roster)>1)
            if outputs is not None:
                while not ui.s.grid_origin and not ui.s.clock.complete:
                    ui.buttons["Step lap"].invoke();wait()
                ui.tabs.select(ui.intel.page);root.update()
                ok("Intervention reset "+sid,ui.intel.record is ui.s.record and ui.intel.record["session"]==sid)
                if index in (7,12,15):
                    ui.intel.mode.select(0);photo(7,sid+"-intel")
                if index==12:
                    ui.intel.mode.select(2);root.update()
                    ok("Spa alternate paths",len(ui.intel.grids[2].get_children())>=2)
                    photo(7,"spa-weather")
                if index==15:
                    ui.intel.mode.select(1);root.update()
                    ok("Monza target rival",len(ui.intel.grids[1].get_children())>=2)
                    photo(7,"monza-rival")
                    ui.intel.mode.select(3);root.update()
                    photo(7,"monza-tyres")
                    ok("Compound age profiles drawn",any(ui.intel.curves.type(q)=="polygon" for q in ui.intel.curves.find_all()))
                ui.tabs.select(2);root.update();ui.crewdesk.runbtn.invoke();wait()
                x=ui.crewdesk.output
                ok("Paired grid "+sid,bool(x) and x["paired"]>0 and x["paired"]+x["unsupported"]==32 and x["mcse"] is not None)
                ok("Grid participants "+sid,len(ui.crewdesk.table.get_children())==len(ui.archive.roster))
                capture_client(root).save(outputs/(sid+"-grid.png"))
        return dict(checks=checks,count=len(checks),australia=au,japan_origin=origin,japan=japan,live=snapshot if outputs else {})
    finally:ui.close()
if __name__=="__main__":
    outputs=Path(sys.argv[1]) if len(sys.argv)>1 else None
    if outputs:outputs.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as d:result=verify(d,outputs)
    if outputs:(outputs/"interactions.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    print(json.dumps(result,indent=2))

