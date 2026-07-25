# -*- coding: utf-8 -*-
import csv, datetime, os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results"); OUTDIR = os.path.join(RES, "figures")
os.makedirs(OUTDIR, exist_ok=True)
plt.rcParams.update({"font.size":10,"font.family":"DejaVu Sans","axes.spines.top":False,"figure.dpi":150})
CC="#178B7A"; FEAT="#1C6EA4"; REL="#DF4526"
rows=list(csv.DictReader(open(os.path.join(RES,"quality_history.csv"),encoding="utf-8")))
d=[datetime.datetime.strptime(r["date"],"%Y-%m-%d") for r in rows]
mi=[float(r["mean_mi"]) for r in rows]; cc=[float(r["avg_cc"]) for r in rows]; blocks=[int(r["blocks"]) for r in rows]
fig,ax=plt.subplots(figsize=(9,3.6))
ax.plot(d,mi,"-o",color=CC,lw=2,ms=3,label="mean maintainability index")
ax.set_ylabel("maintainability index",color=CC); ax.tick_params(axis="y",colors=CC); ax.set_ylim(0,100)
ax.annotate(f"{mi[0]:.0f}",(d[0],mi[0]),textcoords="offset points",xytext=(2,6),fontsize=8,color=CC)
ax.annotate(f"{mi[-1]:.0f}",(d[-1],mi[-1]),textcoords="offset points",xytext=(-14,-14),fontsize=8,color=CC)
ax2=ax.twinx(); ax2.spines["top"].set_visible(False)
ax2.plot(d,cc,"--s",color=FEAT,lw=1.6,ms=3,label="avg cyclomatic complexity")
ax2.set_ylabel("avg cyclomatic complexity",color=FEAT); ax2.tick_params(axis="y",colors=FEAT); ax2.set_ylim(0,12)
ax.set_title("Library maintainability & complexity across releases (v0.2.0 to v0.7.4)",loc="left",fontweight="bold")
ax.text(0.01,0.06,"complexity stays flat (~5.5, rank A-B) as the library triples in size",transform=ax.transAxes,fontsize=8,color=FEAT)
fig.tight_layout(); fig.savefig(os.path.join(OUTDIR,"fig_quality.png")); print("wrote",os.path.join(OUTDIR,"fig_quality.png"))
