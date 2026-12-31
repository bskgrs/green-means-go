"""Public synthetic demo using the unchanged v0.6 model and frontier."""
import argparse
import json
from pathlib import Path
import numpy as np
from adaptive import context, model, draws
from strategy import DEFAULT
from frontier import build


def run_demo():
    s = dict(driver="DEMO", stamp=600., lap=6, compound="HARD", rain=False,
             temperature=20., track="GREEN",
             history=[[i, i, 90 + .4*i + .05*(i % 2)] for i in range(1, 7)],
             age=6, distance=18, remaining=12, session="synthetic", stint=2,
             compounds=["MEDIUM", "HARD"], pit_samples=[], roster_size=1,
             visits=[dict(lap=2)], lane="OPEN")
    p = dict(DEFAULT, finish=True, pitmode="scenario", stock={"HARD": 3, "MEDIUM": 2},
             service_mode="Fixed total")
    m = model(s, context(s, []), p)
    w = draws(m)
    # Invented service component, not measured data.
    w["service"] = np.full_like(w["loss"], 2.5)
    r = dict(origin=s, model=m, diagnostics={}, peers=[],
             interaction=dict(action="Rival stays out", delay=1., train=2.))
    f = build(r, w, [])
    return dict(kind="SYNTHETIC DEMO - NOT REAL F1 DATA", lap=s["lap"],
                distance=s["distance"], worlds=len(w["loss"]), history=s["history"],
                assumptions=dict(pit_loss_s=p["loss"], service_s=2.5, lane=s["lane"],
                                 stock=p["stock"], fresh_gain_s=p["advantage"]),
                decision=r["recommendation"], chosen=f["choice"]["label"],
                reference=f["reference"], flags=f["flags"], rows=r["rows"])


def plot_demo(r, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10, 5), layout="constrained")
    fig.set_facecolor("#101716")
    ax.set_facecolor("#192221")
    ax.barh([x["label"] for x in r["rows"]], [x["delta"] for x in r["rows"]],
            color=["#77e5aa" if x["label"] == r["chosen"] else "#9aa6ad" for x in r["rows"]])
    ax.axvline(0, color="#edf4ef", lw=1)
    ax.invert_yaxis()
    ax.tick_params(colors="#edf4ef")
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_xlabel("Expected remaining-time difference vs " + r["reference"] + " (s)", color="#edf4ef")
    ax.set_title("SYNTHETIC DEMO  |  " + r["chosen"] + " · " + r["decision"], color="#edf4ef", loc="left")
    fig.suptitle("GREEN MEANS GO   /   v0.6 decision frontier", color="#77e5aa", fontsize=15)
    ax.set_xlabel("Expected remaining-time difference vs " + r["reference"] + " (s)\nInvented inputs · paired worlds · not historical validation", color="#edf4ef")
    fig.savefig(path, dpi=145, facecolor=fig.get_facecolor())
    plt.close(fig)


def show_demo(r):
    import tkinter as tk
    from tkinter import ttk
    root = tk.Tk()
    root.title("Green Means Go - Synthetic demo")
    root.geometry("1000x690")
    root.minsize(800, 550)
    root.configure(bg="#101716")
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Treeview", background="#192221", foreground="#edf4ef", fieldbackground="#192221", rowheight=24)
    style.configure("Treeview.Heading", background="#263c35", foreground="#edf4ef")
    def label(text, size=11, color="#edf4ef"):
        tk.Label(root, text=text, bg="#101716", fg=color, font=("Segoe UI", size), anchor="w",
                 justify="left", wraplength=940).pack(fill="x", padx=22, pady=5)
    label("GREEN MEANS GO  /  PUBLIC DEMO", 20, "#77e5aa")
    label(r["kind"], 12, "#efca7d")
    label(f"Lap {r['lap']} of {r['distance']} | {r['worlds']} paired worlds | {r['decision']}: {r['chosen']}", 15)
    label(f"Reference: {r['reference']} | Six invented laps, open lane assumed, 2.5 s fixed service component")
    table = ttk.Treeview(root, columns=("plan","mean","delta","p10","p90"), show="headings", height=12)
    for name, title in zip(table["columns"], ("Plan", "Mean time (s)", "Delta vs reference (s)", "P10 time (s)", "P90 time (s)")):
        table.heading(name, text=title)
        table.column(name, width=155, anchor="center")
    table.tag_configure("chosen", background="#264b3b")
    for row in r["rows"]:
        table.insert("", "end", values=(row["label"], f"{row['mean']:.2f}", f"{row['delta']:+.2f}",
                       f"{row['quantiles'][0]:.2f}", f"{row['quantiles'][2]:.2f}"),
                     tags=("chosen",) if row["label"] == r["chosen"] else ())
    table.pack(fill="both", expand=True, padx=22, pady=8)
    label("Conditions: " + " · ".join(r["flags"]), 10, "#efca7d")
    label("Scenario dispersion, not calibrated confidence intervals. No real race output or live deployment.", 10)
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print demo result, no GUI")
    parser.add_argument("--plot", type=Path, help="Write real synthetic result chart, no GUI")
    args = parser.parse_args()
    result = run_demo()
    if args.json:
        print(json.dumps(result, indent=2))
    if args.plot:
        plot_demo(result, args.plot)
    if not args.json and not args.plot:
        show_demo(result)


if __name__ == "__main__":
    main()
