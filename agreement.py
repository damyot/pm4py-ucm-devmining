# -*- coding: utf-8 -*-
"""Reliability: agreement between the reproducible rule-based classifier
(classify_turns.py) and the gold context-aware labels (manual_labels.py),
computed on the 317 substantive turns. Reports primary-intent accuracy +
Cohen's kappa + per-class F1, and per-flag precision/recall/F1."""
import os, csv
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
OUT, RES = os.path.join(HERE, "out"), os.path.join(HERE, "results")

# gold: gid,session,ts,week,primary(expanded),flags(codes),is_duplicate
gold = {}
CODE2NAME = {"cc":"cross_cutting","ca":"corrects_agent","ui":"user_incorrect","rw":"rework","sc":"scope_change"}
for r in csv.DictReader(open(os.path.join(RES, "turns_labeled.csv"), encoding="utf-8")):
    if r["is_duplicate"] == "1" or r["primary"] in ("interrupt", "other(image/skill)"):
        continue
    flags = {CODE2NAME[c] for c in r["flags"].split("|") if c}
    gold[(r["session"], r["ts"])] = {"primary": r["primary"], "flags": flags}

# rule-based: session,ts,...,primary,flags(names)
rule = {}
for r in csv.DictReader(open(os.path.join(OUT, "user_turns_labeled.csv"), encoding="utf-8")):
    prim = r["primary"]
    prim = {"other": "other", "clarification": "clarification"}.get(prim, prim)
    rule[(r["session"], r["ts"])] = {"primary": prim,
        "flags": set(f for f in r["flags"].split("|") if f)}

keys = [k for k in gold if k in rule]
N = len(keys)

# primary-intent accuracy + kappa
agree = sum(1 for k in keys if gold[k]["primary"] == rule[k]["primary"])
labels = sorted(set(gold[k]["primary"] for k in keys) | set(rule[k]["primary"] for k in keys))
gc = defaultdict(int); rc = defaultdict(int)
for k in keys: gc[gold[k]["primary"]] += 1; rc[rule[k]["primary"]] += 1
po = agree / N
pe = sum((gc[l]/N)*(rc[l]/N) for l in labels)
kappa = (po - pe) / (1 - pe)

# per-class F1 (gold as truth)
per = {}
for l in labels:
    tp = sum(1 for k in keys if gold[k]["primary"] == l and rule[k]["primary"] == l)
    fp = sum(1 for k in keys if gold[k]["primary"] != l and rule[k]["primary"] == l)
    fn = sum(1 for k in keys if gold[k]["primary"] == l and rule[k]["primary"] != l)
    P = tp/(tp+fp) if tp+fp else 0; R = tp/(tp+fn) if tp+fn else 0
    F = 2*P*R/(P+R) if P+R else 0
    per[l] = (gc[l], round(P,2), round(R,2), round(F,2))

# flags
FLAGS = ["cross_cutting","corrects_agent","rework","scope_change","user_incorrect"]
flag_rows = []
for f in FLAGS:
    tp = sum(1 for k in keys if f in gold[k]["flags"] and f in rule[k]["flags"])
    fp = sum(1 for k in keys if f not in gold[k]["flags"] and f in rule[k]["flags"])
    fn = sum(1 for k in keys if f in gold[k]["flags"] and f not in rule[k]["flags"])
    P = tp/(tp+fp) if tp+fp else 0; R = tp/(tp+fn) if tp+fn else 0
    F = 2*P*R/(P+R) if P+R else 0
    flag_rows.append((f, sum(1 for k in keys if f in gold[k]["flags"]), tp, fp, fn, round(P,2), round(R,2), round(F,2)))

# write prompt-free summary
with open(os.path.join(RES, "method_agreement.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["metric","value"])
    w.writerow(["n_turns", N]); w.writerow(["primary_accuracy", round(po,3)]); w.writerow(["primary_cohen_kappa", round(kappa,3)])
    w.writerow([]); w.writerow(["primary_class","gold_n","precision","recall","f1"])
    for l in labels: w.writerow([l, *per[l]])
    w.writerow([]); w.writerow(["flag","gold_n","tp","fp","fn","precision","recall","f1"])
    for r in flag_rows: w.writerow(r)

print(f"Rule-vs-gold on {N} substantive turns")
print(f"  primary-intent accuracy = {po:.1%}   Cohen's kappa = {kappa:.2f}\n")
print("  per-class (gold_n P R F1):")
for l in labels: print(f"    {l:<16}{per[l][0]:>4}  {per[l][1]:.2f} {per[l][2]:.2f} {per[l][3]:.2f}")
print("\n  flags (gold_n P R F1):")
for r in flag_rows: print(f"    {r[0]:<16}{r[1]:>4}  {r[5]:.2f} {r[6]:.2f} {r[7]:.2f}")
