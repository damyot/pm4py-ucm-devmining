# -*- coding: utf-8 -*-
"""Two-period figures (prompt-free inputs only): results/ (Period 1, the paper,
v0.2.0 -> v0.7.4) and results_period2/ (v0.7.5 -> v0.9.1). Run period2_results.py
first. Writes results_period2/figures/figA..figE."""
import os, csv, datetime
from collections import defaultdict, Counter
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "results_period2"); BASE = os.path.join(HERE, "results")
FIG = os.path.join(DATA, "figures"); os.makedirs(FIG, exist_ok=True)
INK = "#14213D"; SOFT = "#4A5568"; P1 = "#1C6EA4"; P2 = "#E07B00"; GRAY = "#A9B0BA"
FIX = "#C0392B"; FEAT = "#1C6EA4"; CA = "#8E2DC5"; CC = "#178B7A"; BAND = "#FBEBD3"
plt.rcParams.update({"font.size": 18, "font.family": "DejaVu Sans", "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150, "axes.edgecolor": SOFT,
                     "text.color": INK, "axes.labelcolor": INK, "xtick.color": SOFT, "ytick.color": SOFT,
                     "savefig.transparent": True})
W, H = 16.64, 6.6
CUT = datetime.datetime(2026, 7, 25)   # between v0.7.4 (Jul 22) and v0.7.5 (Jul 28)


def rd(path): return list(csv.DictReader(open(path, encoding="utf-8")))
def dt(s): return datetime.datetime.strptime(s, "%Y-%m-%d")
def save(fig, name):
    fig.tight_layout(); fig.savefig(os.path.join(FIG, name)); plt.close(fig); print("wrote", name)


def shade(ax, end):
    ax.axvspan(CUT, end, color=BAND, zorder=0)


# ===== A: timeline (commits/day, releases, test growth) =====
daily = rd(os.path.join(DATA, "commits_daily.csv")); tags = rd(os.path.join(DATA, "tags.csv"))
hist = rd(os.path.join(DATA, "tests_history.csv"))
end = dt(daily[-1]["date"]) + datetime.timedelta(days=4)
fig, ax = plt.subplots(figsize=(W, H))
shade(ax, end)
ax.bar([dt(d["date"]) for d in daily], [int(d["commits"]) for d in daily], width=1.0, color=GRAY, zorder=2)
for t in tags: ax.axvline(dt(t["date"]), color="#DF4526", lw=1.0, alpha=0.45, zorder=1)
ax.set_ylabel("commits / day"); ax.set_ylim(0, 40)
ax2 = ax.twinx(); ax2.spines["top"].set_visible(False)
td = [dt(h["date"]) for h in hist]; tf = [int(h["test_funcs"]) for h in hist]
ax2.plot(td, tf, color=CC, lw=3.5, zorder=3)
ax2.set_ylabel("test functions", color=CC); ax2.tick_params(axis="y", colors=CC); ax2.set_ylim(0, 1600)
p1f = max(int(h["test_funcs"]) for h in hist if dt(h["date"]) <= dt("2026-07-22"))
ax2.annotate(str(tf[0]), (td[0], tf[0]), textcoords="offset points", xytext=(14, -26), color=CC, fontweight="bold")
ax2.annotate(str(p1f), (dt("2026-07-22"), p1f), textcoords="offset points", xytext=(-58, 8), color=CC, fontweight="bold")
ax2.annotate(f"{tf[-1]:,}", (td[-1], tf[-1]), textcoords="offset points", xytext=(-78, 6), color=CC, fontweight="bold")
ax.text(dt("2026-05-14"), 39, "Period 1 · to v0.7.4 · 20 releases", color=P1, fontweight="bold", va="top")
ax.text(CUT + datetime.timedelta(days=3), 39, "Period 2 · to v0.9.1 · 16 releases", color=P2, fontweight="bold", va="top")
ax.text(dt("2026-05-14"), 35.2, "grey bars: commits/day · red lines: releases", color=SOFT, fontsize=15, va="top")
ax.xaxis.set_major_locator(mdates.MonthLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
ax.set_xlim(dt("2026-05-10"), end)
save(fig, "figA_timeline.png")

# ===== labelled turns =====
T = [dict(r, period=k) for k, d in (("1", BASE), ("2", DATA)) for r in rd(os.path.join(d, "turns_labeled.csv"))
     if r["is_duplicate"] != "1" and r["primary"] not in ("interrupt", "other(image/skill)")]
per = {1: [r for r in T if r["period"] == "1"], 2: [r for r in T if r["period"] == "2"]}
N = {k: len(v) for k, v in per.items()}; print("substantive turns", N)

# ===== B: intent + flag mix, % of substantive turns per period =====
order = ["fix", "feature", "release_ops", "clarification", "design", "docs", "meta_process", "test_qa",
         "data_analysis", "refactor"]
flag_names = [("ca", "corrects_agent"), ("cc", "cross_cutting"), ("rw", "rework"), ("sc", "scope_change"),
              ("ui", "user_incorrect")]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(W, H), gridspec_kw={"width_ratios": [1.25, 1]})
hh = 0.38
for k, col, off in ((1, P1, -hh / 2), (2, P2, hh / 2)):
    c = Counter(r["primary"] for r in per[k])
    vals = [100 * c[o] / N[k] for o in order]
    ys = [i + off for i in range(len(order))]
    a1.barh(ys, vals, hh, color=col, label=f"Period {k} (n={N[k]})")
    for y, v in zip(ys, vals): a1.text(v + 0.5, y, f"{v:.0f}%" if v >= 1 else f"{v:.1f}%", va="center", fontsize=14)
    f = Counter(x for r in per[k] for x in r["flags"].split("|") if x)
    fv = [100 * f[a] / N[k] for a, _ in flag_names]
    ys = [i + off for i in range(len(flag_names))]
    a2.barh(ys, fv, hh, color=col)
    for y, v in zip(ys, fv): a2.text(v + 0.3, y, f"{v:.1f}%", va="center", fontsize=14)
a1.set_yticks(range(len(order))); a1.set_yticklabels(order); a1.invert_yaxis()
a1.set_xlabel("% of substantive turns"); a1.set_title("Primary intent", loc="left", fontweight="bold")
a1.legend(frameon=False, loc="lower right"); a1.set_xlim(0, 40)
a2.set_yticks(range(len(flag_names))); a2.set_yticklabels([b for _, b in flag_names]); a2.invert_yaxis()
a2.set_xlabel("% of substantive turns"); a2.set_title("Flags (non-exclusive)", loc="left", fontweight="bold")
a2.set_xlim(0, 22)
save(fig, "figB_intent_flags.png")

# ===== C: weekly interaction mix =====
weeks = defaultdict(Counter)
for r in T:
    w = r["week"]; weeks[w][r["primary"]] += 1
    for f in r["flags"].split("|"):
        if f: weeks[w]["#" + f] += 1
allw = [f"2026-W{i:02d}" for i in range(20, 47)]
fig, ax = plt.subplots(figsize=(W, H)); wd = 0.21; xs = list(range(len(allw)))
first_p2 = allw.index("2026-W31")
ax.axvspan(first_p2 - 0.5, len(allw) - 0.5, color=BAND, zorder=0)
for j, (key, lab, col) in enumerate((("feature", "feature", FEAT), ("fix", "fix", FIX),
                                     ("#ca", "corrects_agent", CA), ("#cc", "cross_cutting", CC))):
    ax.bar([x + (j - 1.5) * wd for x in xs], [weeks[w][key] for w in allw], wd, label=lab, color=col, zorder=2)
ax.set_xticks(xs); ax.set_xticklabels([w[-3:] for w in allw], fontsize=14)
ax.set_ylabel("turns / week"); ax.legend(frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.68, 0.9))
ax.text(-0.4, 33.6, "Period 1", color=P1, fontweight="bold"); ax.text(first_p2 - 0.3, 33.6, "Period 2", color=P2, fontweight="bold")
ax.set_xlim(-0.6, len(allw) - 0.4); ax.set_ylim(0, 36)
save(fig, "figC_weekly_mix.png")

# ===== D: maintainability & complexity across releases =====
q = rd(os.path.join(DATA, "quality_history.csv"))
d = [dt(r["date"]) for r in q]; mi = [float(r["mean_mi"]) for r in q]; cc = [float(r["avg_cc"]) for r in q]
sl = [int(r["sloc"]) / 1000 for r in q]
i74 = [r["tag"] for r in q].index("v0.7.4")
fig, ax = plt.subplots(figsize=(W, H))
shade(ax, end)
ax.plot(d, mi, "-o", color=CC, lw=3, ms=6, label="mean maintainability index (0–100)")
ax.set_ylabel("maintainability index", color=CC); ax.tick_params(axis="y", colors=CC); ax.set_ylim(0, 100)
for i, dx in ((0, 6), (i74, -12), (len(q) - 1, -14)):
    ax.annotate(f"{mi[i]:.0f}", (d[i], mi[i]), textcoords="offset points", xytext=(dx, 10), color=CC, fontweight="bold")
ax2 = ax.twinx(); ax2.spines["top"].set_visible(False)
ax2.plot(d, cc, "--s", color=P1, lw=2.5, ms=5, label="avg cyclomatic complexity")
ax2.plot(d, sl, ":", color=SOFT, lw=2.5, label="library size (k SLOC)")
ax2.set_ylabel("avg complexity  ·  k SLOC", color=SOFT); ax2.set_ylim(0, 20)
for i, dx in ((0, 6), (i74, -16), (len(q) - 1, -30)):
    ax2.annotate(f"{cc[i]:.1f}", (d[i], cc[i]), textcoords="offset points", xytext=(dx, 9), color=P1, fontweight="bold")
    ax2.annotate(f"{sl[i]:.1f}k", (d[i], sl[i]), textcoords="offset points", xytext=(dx - 6, (-26 if i == 0 else 10)), color=SOFT, fontweight="bold")
h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
ax.legend(h1 + h2, l1 + l2, frameon=False, loc="lower right", fontsize=15)
ax.text(dt("2026-05-14"), 96, "Period 1", color=P1, fontweight="bold", va="top")
ax.text(CUT + datetime.timedelta(days=3), 96, "Period 2", color=P2, fontweight="bold", va="top")
ax.xaxis.set_major_locator(mdates.MonthLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
ax.set_xlim(dt("2026-05-10"), end)
save(fig, "figD_quality.png")

# ===== E: effort by modeling concern, share of topic-bearing turns =====
p1 = {r["topic"]: r for r in rd(os.path.join(BASE, "topic_by_intent.csv"))}
n1 = sum(int(r["total"]) for r in p1.values())
p2 = {r["topic"]: r for r in rd(os.path.join(DATA, "topic_by_intent.csv"))}
n2 = sum(int(r["total"]) for r in p2.values())
concerns = ["scenarios & conditions", "visualization & layout", "mining & filtering", "release & CI",
            "dashboards", "web/Streamlit UI", "docs & paper", "families & compare", "performance & heat-maps",
            "jUCMNav export/round-trip"]
fig, ax = plt.subplots(figsize=(W, H)); hh = 0.38
for k, col, off in ((1, P1, -hh / 2), (2, P2, hh / 2)):
    for i, cn in enumerate(concerns):
        if k == 1:
            n = int(p1[cn]["total"]) if cn in p1 else 0; ca = int(p1[cn]["corrects_agent"]) if cn in p1 else 0; tot = n1
        else:
            n = int(p2[cn]["total"]) if cn in p2 else 0; ca = int(p2[cn]["corrects_agent"]) if cn in p2 else 0; tot = n2
        v = 100 * n / tot
        ax.barh(i + off, v, hh, color=col, label=(f"Period {k} (n={tot} topic-bearing turns)" if i == 0 else None))
        ax.text(v + 0.3, i + off, f"{n}" + (f"  ·  {ca} correction{'s' if ca > 1 else ''}" if ca else ""), va="center", fontsize=14)
ax.set_yticks(range(len(concerns))); ax.set_yticklabels(["docs" if c == "docs & paper" else c for c in concerns])
ax.invert_yaxis(); ax.set_xlabel("% of topic-bearing turns"); ax.set_xlim(0, 36)
ax.legend(frameon=False, loc="lower right")
save(fig, "figE_concerns.png")
