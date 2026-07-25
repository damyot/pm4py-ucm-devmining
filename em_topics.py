# -*- coding: utf-8 -*-
"""EM-topic slice (refined against gold labels): assign each *topic-bearing*
substantive user turn to the modeling/tool concern it primarily touches, and
cross-tabulate topic x gold-intent to show which concerns cost the most fixing
and agent correction. Steering/housekeeping turns (clarification, meta_process)
are excluded from the effort denominator. Keyword-based + gold-intent join.
Emits prompt-free results/em_topic_distribution.csv and results/topic_by_intent.csv."""
import os, json, csv, re
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
OUT, RES = os.path.join(HERE, "out"), os.path.join(HERE, "results")

TOPICS = [
 ("scenarios & conditions", ["scenario","variant","data-driven","decision tree","or-fork","or-form",
     "condition","loop_counter","loop counter","minimiz","boolean","variant_id","replay","coverage",
     "partial order","start point","end point","enumeration","deadlock"]),
 ("visualization & layout", ["png","svg","render","colour","color","label","layout","thickness","arrow",
     "graphviz","resolution","zoom","scrollbar","empty point","bold","font","pastel","contour","diagram look"]),
 ("dashboards", ["dashboard","widget","kpi","gauge","histogram","box plot","boxplot","scorecard",
     "formula","pin","drag","donut","pie chart","ƒ"]),
 ("performance & heat-maps", ["performance overlay","overlay","heat-map","heatmap","frequency",
     "median_time","sojourn","cycle time","service time","mean_time","metric"]),
 ("families & compare", ["family","families","compare","comparison","per-family","per family","member",
     "umbrella","dynamic stub"]),
 ("decomposition & stubs", ["decompos","stub","plug-in","plugin","max_leaves","min_leaves","aggressive"]),
 ("performers & components", ["performer","resource","org:role","org:resource","role column","binding","component"]),
 ("jUCMNav export/round-trip", [".jucm","jucmnav","xmi","round-trip","deltax","linecolor","featurenotfound",
     "metadata","enumerationtype"]),
 ("mining & filtering", ["inductive","split miner","threshold","noise","filter","renam","xes","csv",
     "process tree","tree","min support","column mapping"]),
 ("web/Streamlit UI", ["streamlit","web app","sidebar","upload","slider","tab","deploy","cloud","use_column_width",
     "refresh","panel","modal","button"]),
 ("sessions & save/load", ["save","load","resume","serializ","ucmproj","persist","project file",
     "store and resume","drift"]),
 ("code/notebook export", ["code export","code_export","python code","notebook","ipynb","automatable","script"]),
 ("metamodel/object-model", ["object model","metamodel","respref","componentelement","responsibility",
     "scenariodef","class diagram","domain model"]),
 ("tests & QA", ["test","coverage","oracle","bandit","security","validation","fitness"]),
 ("docs & paper", ["readme","tutorial","paper","latex","documentation","docstring","ethics","review","badge"]),
 ("release & CI", ["release","version","pull request","merge","branch","pypi","github action","node.js"]),
]
PATS = [(name, re.compile("|".join(re.escape(k) for k in ks), re.I)) for name, ks in TOPICS]

CODE2NAME = {"cc":"cross_cutting","ca":"corrects_agent","ui":"user_incorrect","rw":"rework","sc":"scope_change"}
STEER = {"clarification", "meta_process", "other(image/skill)", "interrupt"}
gold = {}
for r in csv.DictReader(open(os.path.join(RES, "turns_labeled.csv"), encoding="utf-8")):
    if r["is_duplicate"] == "1": continue
    gold[int(r["gid"])] = {"primary": r["primary"],
        "flags": {CODE2NAME[c] for c in r["flags"].split("|") if c}}

turns = [json.loads(l) for l in open(os.path.join(OUT, "user_turns.jsonl"), encoding="utf-8")]
turns.sort(key=lambda t: (t["session"], t["ts"]))

topic_ct = Counter(); by_intent = defaultdict(Counter); rows = []
INTENTS = ["feature", "fix", "docs", "release_ops", "design", "refactor", "test_qa", "data_analysis"]
for gid, t in enumerate(turns, 1):
    g = gold.get(gid)
    if not g or g["primary"] in STEER:  # topic-bearing effort only
        continue
    txt = t["text"].lower()
    scores = {name: len(p.findall(txt)) for name, p in PATS}
    best = max(scores.items(), key=lambda x: x[1])
    topic = best[0] if best[1] > 0 else "other/uncategorised"
    topic_ct[topic] += 1
    by_intent[topic][g["primary"]] += 1
    if "corrects_agent" in g["flags"]: by_intent[topic]["#corrects_agent"] += 1
    if "cross_cutting" in g["flags"]: by_intent[topic]["#cross_cutting"] += 1
    rows.append((gid, topic, g["primary"]))

N = sum(topic_ct.values())
with open(os.path.join(RES, "em_topic_distribution.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["topic", "turns", "pct_of_topic_bearing"])
    for k, v in topic_ct.most_common(): w.writerow([k, v, round(100*v/N, 1)])
with open(os.path.join(RES, "topic_by_intent.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["topic", "total", "fix", "feature", "pct_fix", "corrects_agent", "cross_cutting"])
    for k, v in topic_ct.most_common():
        c = by_intent[k]; tot = v
        w.writerow([k, tot, c["fix"], c["feature"], round(100*c["fix"]/tot, 0),
                    c["#corrects_agent"], c["#cross_cutting"]])

print(f"EM-topic slice over {N} topic-bearing turns (steering/housekeeping excluded):\n")
print(f"  {'topic':<28}{'n':>4} {'%':>5}   {'fix%':>5} {'#corr':>6} {'#cc':>4}")
for k, v in topic_ct.most_common():
    c = by_intent[k]
    print(f"  {k:<28}{v:>4} {100*v/N:4.1f}%   {100*c['fix']/v:4.0f}% {c['#corrects_agent']:>6} {c['#cross_cutting']:>4}")
print(f"\nWrote em_topic_distribution.csv + topic_by_intent.csv to {RES}")
