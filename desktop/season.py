"""Offline season inventory and explicitly requested 2025 data recovery."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from functools import lru_cache

HERE=Path(__file__).resolve().parent
calendar_bytes=(HERE/"season_2025.json").read_bytes()
if hashlib.sha256(calendar_bytes).hexdigest()!="93dfe404d9672aacb20fb1fe3da7ecff3ae77e6d0d1827a4f881a392ce55f356":
    raise ValueError("Season manifest hash mismatch")
EVENTS=json.loads(calendar_bytes)
CACHE=Path(os.environ.get("LOCALAPPDATA",Path.home()))/"GreenMeansGo"/"season-2025"
def sha(path):
    with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()

def supplement(name):
    manifest=HERE/"season_pit/9971-alignment.json"
    if sha(manifest)!="e18023715197f8e708a730eff08042c25df10d5aad78013427ae777d5515c544":
        raise ValueError("Spain time binding mismatch")
    path=manifest.parent/("9971-"+name)
    if sha(path)!=json.loads(manifest.read_bytes())["files"][path.name]:
        raise ValueError("Unverified supplemental feed")
    return path
def source_dir(session,root):
    event=EVENTS[session]
    original=root/"outputs/runs"/event["rel"]
    return original if all((original/n).is_file() for n in event["source"]) else CACHE/session/"timing"
def status(session,root):
    if session not in EVENTS:return "Unsupported"
    e=EVENTS[session]
    if any(not (HERE/"season_pit"/f"{e['key']}-{kind}.json").is_file() for kind in ("drivers","session_result","pit")):
        return "Unsupported"
    if not all((source_dir(session,root)/n).exists() for n in e["source"]):return "Download required"
    telemetry=root/".cache/fastf1/2025"/e["cache"]
    if not e["utc"] or not all(e["feeds"].values()) or any(not (telemetry/(n+".ff1pkl")).exists() for n in ("position_data","car_data")):return "Partial data"
    return "Ready"

def restore(session,root,cancel,progress):
    """Recover timing via the existing public FastF1 builder, in a private cache."""
    e=EVENTS[session]
    state=status(session,root)
    if state=="Unsupported":raise ValueError("Missing race feed. Restore the verified season_pit bundle.")
    if state!="Download required":return
    parent=CACHE/session
    parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        dest=Path(tmp)/"timing"
        env=dict(os.environ,PYTHONPATH=str(root/"src"),PYTHONDONTWRITEBYTECODE="1")
        args=[sys.executable,"-m","green_means_go","--year","2025","--round",str(int(session[5:7])),"--session","R",
              "--cache",str(CACHE/"fastf1"),"--output",str(dest)]
        snapshot=root/"outputs/runs"/e["rel"]/"source_snapshot.json"
        operation="Downloading "+e["label"]+" · preparing timing from FastF1"
        if snapshot.is_file():
            if sha(snapshot)!=e["source"][snapshot.name]:raise ValueError("Unverified source snapshot")
            args=[sys.executable,"-m","green_means_go","--snapshot",str(snapshot),"--output",str(dest)]
            operation="Rebuilding "+e["label"]+" from verified local snapshot"
        progress(operation)
        (CACHE/"fastf1").mkdir(exist_ok=True)
        with (Path(tmp)/"download.log").open("w+",encoding="utf8") as log:
            child=subprocess.Popen(args,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            while child.poll() is None:
                if cancel.wait(.25):
                    child.terminate();child.wait();raise InterruptedError("Download cancelled")
                progress(operation)
            if child.returncode:
                log.seek(0);raise OSError(operation+" failed. "+log.read()[-350:])
        for i,(name,expected) in enumerate(e["source"].items(),1):
            progress(f"Verifying {name} ({i}/{len(e['source'])})")
            if sha(dest/name)!=expected:raise ValueError("Upstream revision differs from accepted timing: "+name)
        if cancel.is_set():raise InterruptedError("Download cancelled")
        if (parent/"timing").exists():raise OSError(f"Incomplete cache. Move {parent/'timing'} aside before retrying.")
        dest.rename(parent/"timing")

@lru_cache(maxsize=100)
def feed(session,kind):
    e=EVENTS[session]
    name=str(e["key"])+"-"+kind+".json"
    p=HERE/"season_pit"/name
    if kind not in ("drivers","pit","session_result") or not e.get("public",{}).get(kind):return []
    if sha(p)!=e["public"][kind]:raise ValueError("Season feed hash: "+name)
    rows=json.loads(p.read_bytes())
    if any(r["session_key"]!=e["key"] for r in rows):raise ValueError("Race feed identity")
    return rows
