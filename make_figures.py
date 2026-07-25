# -*- coding: utf-8 -*-
"""Generate the paper figures from the prompt-free results/ CSVs."""
import os, csv, datetime
from collections import defaultdict, Counter
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
FIG = os.path.join(RES, "figures"); os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({"font.size": 10, "font.family": "DejaVu Sans", "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150})
INK="#252525"; FIX="#C0392B"; FEAT="#1C6EA4"; CA="#8E2DC5"; CC="#178B7A"; GRAY="#9AA0A6"; REL="#DF4526"

def rd(fn):
    p=os.path.join(RES,fn)
    return list(csv.DictReader(open(p,encoding="utf-8"))) if os.path.exists(p) else []

def dt(s): return datetime.datetime.strptime(s,"%Y-%m-%d")

# ---------- weekly turn data from labelled turns ----------
weeks=defaultdict(lambda:Counter())
for r in rd("turns_labeled.csv"):
    if r["is_duplicate"]=="1" or r["primary"] in ("interrupt","other(image/skill)"): continue
    w=r["week"]; weeks[w][r["primary"]]+=1
    for f in r["flags"].split("|"):
        if f: weeks[w]["#"+f]+=1
W=sorted(weeks); xs=range(len(W))

# ===== FIG 1: development timeline (commits/day + releases + test growth) =====
daily=rd("commits_daily.csv"); tags=rd("tags.csv"); hist=rd("tests_history.csv")
if daily:
    fig,ax=plt.subplots(figsize=(9,3.6))
    dates=[dt(d["date"]) for d in daily]; commits=[int(d["commits"]) for d in daily]
    ax.bar(dates,commits,width=1.0,color=GRAY,label="commits / day")
    ax.set_ylabel("commits / day",color=INK); ax.set_ylim(0,max(commits)+1)
    # test-function growth on right axis (full history)
    ax2=ax.twinx(); ax2.spines["top"].set_visible(False)
    td=[dt(h["date"]) for h in hist]; tfu=[int(h["test_funcs"]) for h in hist]
    ax2.plot(td,tfu,color=CC,lw=2,label="test functions")
    ax2.set_ylabel("test functions",color=CC); ax2.tick_params(axis="y",colors=CC)
    for t in tags:  # release markers
        ax.axvline(dt(t["date"]),color=REL,lw=0.5,alpha=0.35)
    ax.set_title("PM4Py-UCM development timeline (commits, releases, test growth)",loc="left",fontweight="bold")
    ax.text(0.01,0.92,f"{len(tags)} releases · May 13–Jul 22 2026",transform=ax.transAxes,color=REL,fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(FIG,"fig1_timeline.png")); plt.close(fig)

# ===== FIG 2: intent + flag mix =====
intent=rd("intent_distribution.csv"); flags=rd("flag_distribution.csv")
if intent:
    fig,(a1,a2)=plt.subplots(1,2,figsize=(9.5,4))
    names=[r["primary"] for r in intent][::-1]; vals=[int(r["count"]) for r in intent][::-1]
    cols=[FIX if n=="fix" else FEAT if n=="feature" else GRAY for n in names]
    a1.barh(names,vals,color=cols)
    for i,v in enumerate(vals): a1.text(v+0.5,i,str(v),va="center",fontsize=8)
    a1.set_title("Primary intent (317 substantive turns)",loc="left",fontweight="bold")
    fn=[r["flag"] for r in flags][::-1]; fv=[int(r["count"]) for r in flags][::-1]
    fc=[CA if n=="corrects_agent" else CC if n=="cross_cutting" else GRAY for n in fn]
    a2.barh(fn,fv,color=fc)
    for i,v in enumerate(fv): a2.text(v+0.4,i,str(v),va="center",fontsize=8)
    a2.set_title("Cross-cutting flags (non-exclusive)",loc="left",fontweight="bold")
    fig.tight_layout(); fig.savefig(os.path.join(FIG,"fig2_intent_flags.png")); plt.close(fig)

# ===== FIG 3: weekly feat/fix/corrections bursts =====
if W:
    fig,ax=plt.subplots(figsize=(9,3.8)); wd=0.2
    ax.bar([x-1.5*wd for x in xs],[weeks[w]["feature"] for w in W],wd,label="feature",color=FEAT)
    ax.bar([x-0.5*wd for x in xs],[weeks[w]["fix"] for w in W],wd,label="fix",color=FIX)
    ax.bar([x+0.5*wd for x in xs],[weeks[w]["#ca"] for w in W],wd,label="corrects_agent",color=CA)
    ax.bar([x+1.5*wd for x in xs],[weeks[w]["#cc"] for w in W],wd,label="cross_cutting",color=CC)
    ax.set_xticks(list(xs)); ax.set_xticklabels([w.replace("2026-","") for w in W])
    ax.set_ylabel("turns"); ax.legend(frameon=False,ncol=4,fontsize=8,loc="upper center")
    ax.set_title("Weekly interaction mix — two build bursts (core W20, dashboards/families W29)",
                 loc="left",fontweight="bold")
    fig.tight_layout(); fig.savefig(os.path.join(FIG,"fig3_weekly_bursts.png")); plt.close(fig)

# ===== FIG 4: full-history test-function growth =====
if hist:
    fig,ax=plt.subplots(figsize=(9,3.6))
    d=[dt(h["date"]) for h in hist]; fu=[int(h["test_funcs"]) for h in hist]; fl=[int(h["test_files"]) for h in hist]
    ax.plot(d,fu,"-",color=CC,lw=2,label="test functions")
    ax.fill_between(d,fu,color=CC,alpha=0.12)
    for h in hist:
        if h["tag"]: ax.axvline(dt(h["date"]),color=REL,lw=0.5,alpha=0.3)
    ax.annotate(str(fu[0]),(d[0],fu[0]),textcoords="offset points",xytext=(2,6),fontsize=8,color=CC)
    ax.annotate(str(fu[-1]),(d[-1],fu[-1]),textcoords="offset points",xytext=(-22,-12),fontsize=8,color=CC)
    ax.set_ylabel("test functions (def test_)",color=CC)
    ax2=ax.twinx(); ax2.spines["top"].set_visible(False)
    ax2.plot(d,fl,"--",color=FEAT,lw=1.2,label="test files")
    ax2.set_ylabel("test files",color=FEAT); ax2.tick_params(axis="y",colors=FEAT)
    ax.set_title("Test-suite growth over the full history (108 to 691 test functions)",
                 loc="left",fontweight="bold")
    ax.text(0.01,0.9,"vertical lines = releases",transform=ax.transAxes,fontsize=8,color=REL)
    fig.tight_layout(); fig.savefig(os.path.join(FIG,"fig4_test_growth.png")); plt.close(fig)

# ===== FIG 5: effort by modeling concern x intent =====
tbi = rd("topic_by_intent.csv")
if tbi:
    tbi = [r for r in tbi if r["topic"] != "other/uncategorised"][:12][::-1]
    names = [r["topic"] for r in tbi]
    fixv = [int(r["fix"]) for r in tbi]; featv = [int(r["feature"]) for r in tbi]
    othv = [int(r["total"]) - int(r["fix"]) - int(r["feature"]) for r in tbi]
    corr = [int(r["corrects_agent"]) for r in tbi]
    fig, ax = plt.subplots(figsize=(9.5, 4.6)); y = range(len(names))
    ax.barh(y, fixv, color=FIX, label="fix")
    ax.barh(y, featv, left=fixv, color=FEAT, label="feature")
    ax.barh(y, othv, left=[a+b for a,b in zip(fixv,featv)], color=GRAY, label="other intents")
    for i,(t,c) in enumerate(zip([int(r["total"]) for r in tbi], corr)):
        ax.text(t+0.3, i, f"{t}"+(f"  ({c}✎)" if c else ""), va="center", fontsize=8, color=INK)
    ax.set_yticks(list(y)); ax.set_yticklabels(names)
    ax.set_xlabel("topic-bearing turns"); ax.legend(frameon=False, ncol=3, fontsize=8, loc="lower right")
    ax.set_title("Effort by modeling concern (✎ = agent-correction turns)", loc="left", fontweight="bold")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig5_topic_intent.png")); plt.close(fig)

print("wrote figures to", FIG)
for f in sorted(os.listdir(FIG)): print("  ", f)
