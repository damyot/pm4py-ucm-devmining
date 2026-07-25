# -*- coding: utf-8 -*-
"""First-pass code-quality + security metrics for pm4py-ucm (radon + bandit)."""
import subprocess, json, sys, os
REPO = os.environ.get("PROJECT_REPO", r"C:\Users\jucmn\Claude\pm4py-ucm")
TARGETS = [t for t in os.environ.get("PROJECT_PACKAGES", "pm4py_ucm,web").split(",") if t]

def run(args):
    return subprocess.run(args, cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace")

def radon_json(kind):
    r = run(["radon", kind, *TARGETS, "-j"])
    try: return json.loads(r.stdout)
    except Exception as e:
        print("radon", kind, "parse fail", e, r.stdout[:200]); return {}

# ---- Cyclomatic complexity ----
cc = radon_json("cc")
blocks = [b for f in cc.values() if isinstance(f, list) for b in f]
comp = [b["complexity"] for b in blocks]
rank = lambda c: "A" if c<=5 else "B" if c<=10 else "C" if c<=20 else "D" if c<=30 else "E" if c<=40 else "F"
from collections import Counter
rc = Counter(rank(c) for c in comp)
worst = sorted(blocks, key=lambda b:-b["complexity"])[:5]

# ---- Maintainability Index ----
mi = radon_json("mi")
mis = [(f, v["mi"], v["rank"]) for f, v in mi.items() if isinstance(v, dict)]
mivals = [m[1] for m in mis]
mi_rank = Counter(m[2] for m in mis)
worst_mi = sorted(mis, key=lambda m: m[1])[:5]

# ---- Raw (LOC) ----
raw = radon_json("raw")
tot = {"loc":0,"lloc":0,"sloc":0,"comments":0,"blank":0}
for f, v in raw.items():
    if isinstance(v, dict):
        for k in tot: tot[k]+=v.get(k,0)

# ---- Bandit ----
b = run(["bandit","-r",*TARGETS,"-q","-f","json"])
try: bj = json.loads(b.stdout)
except Exception: bj = {"results":[],"metrics":{}}
sev = Counter(r["issue_severity"] for r in bj.get("results",[]))
conf = Counter(r["issue_confidence"] for r in bj.get("results",[]))
nloc_scanned = bj.get("metrics",{}).get("_totals",{}).get("loc","?")

print("="*60)
print("CYCLOMATIC COMPLEXITY (radon cc)")
print(f"  blocks analysed: {len(comp)}   avg CC: {sum(comp)/len(comp):.2f}   max: {max(comp)}")
print(f"  rank dist: " + " ".join(f"{k}={rc.get(k,0)}" for k in "ABCDEF"))
print(f"  %A (simple, CC<=5): {100*rc.get('A',0)/len(comp):.1f}%")
print("  most complex blocks:")
for w in worst: print(f"    CC {w['complexity']:>3}  {w['name']} ({os.path.basename(w.get('filename',''))}:{w['lineno']})")
print()
print("MAINTAINABILITY INDEX (radon mi, 0-100, higher=better)")
print(f"  files: {len(mis)}   mean MI: {sum(mivals)/len(mivals):.1f}   min: {min(mivals):.1f}")
print(f"  rank dist: " + " ".join(f"{k}={mi_rank.get(k,0)}" for k in "ABC"))
print(f"  files rated A (MI>=20): {mi_rank.get('A',0)}/{len(mis)} ({100*mi_rank.get('A',0)/len(mis):.0f}%)")
print("  lowest MI files:")
for f,v,rk in worst_mi: print(f"    MI {v:5.1f} [{rk}]  {f}")
print()
print("SIZE (radon raw)")
print(f"  LOC {tot['loc']:,}  SLOC {tot['sloc']:,}  comments {tot['comments']:,}  blank {tot['blank']:,}")
print(f"  comment ratio: {100*tot['comments']/max(tot['sloc'],1):.1f}% of SLOC")
print()
print("SECURITY (bandit SAST)")
print(f"  LOC scanned: {nloc_scanned}   findings: {sum(sev.values())}")
print(f"  by severity: HIGH={sev.get('HIGH',0)} MEDIUM={sev.get('MEDIUM',0)} LOW={sev.get('LOW',0)}")
print(f"  by confidence: HIGH={conf.get('HIGH',0)} MEDIUM={conf.get('MEDIUM',0)} LOW={conf.get('LOW',0)}")
for r in bj.get("results",[])[:6]:
    print(f"    [{r['issue_severity']}/{r['issue_confidence']}] {r['test_id']} {r['issue_text'][:60]} ({os.path.basename(r['filename'])}:{r['line_number']})")

# save json summary
out = {"cc":{"n":len(comp),"avg":sum(comp)/len(comp),"max":max(comp),"rank":dict(rc)},
       "mi":{"n":len(mis),"mean":sum(mivals)/len(mivals),"min":min(mivals),"rank":dict(mi_rank)},
       "raw":tot,
       "bandit":{"total":sum(sev.values()),"severity":dict(sev),"confidence":dict(conf),"loc":nloc_scanned}}
_res = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results"); os.makedirs(_res, exist_ok=True)
json.dump(out, open(os.path.join(_res, "quality_summary.json"), "w"), indent=2)
print("\nsaved results/quality_summary.json")
