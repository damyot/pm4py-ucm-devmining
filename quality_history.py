# -*- coding: utf-8 -*-
"""Maintainability & complexity of the pm4py_ucm library across release tags.
For each tag: git-archive the pm4py_ucm subtree, run radon mi/cc on it, aggregate."""
import subprocess, json, os, tarfile, tempfile, csv
REPO = os.environ.get("PROJECT_REPO", r"C:\Users\jucmn\Claude\pm4py-ucm")
PKG = os.environ.get("PROJECT_PACKAGE", "pm4py_ucm")   # import package to archive/analyse
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(OUT, exist_ok=True)

def git(*a):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout

tags = []
for line in git("for-each-ref", "--sort=creatordate", "--format=%(refname:short)\t%(creatordate:short)", "refs/tags").splitlines():
    if "\t" in line:
        name, date = line.split("\t"); tags.append((name, date))

rows = []
for tag, date in tags:
    with tempfile.TemporaryDirectory() as td:
        tar = os.path.join(td, "a.tar")
        with open(tar, "wb") as fh:
            fh.write(subprocess.run(["git", "-C", REPO, "archive", tag, PKG, "--format=tar"],
                                     capture_output=True).stdout)
        try:
            with tarfile.open(tar) as t: t.extractall(td)
        except Exception:
            continue
        pkg = os.path.join(td, PKG)
        if not os.path.isdir(pkg): continue
        mi = subprocess.run(["radon", "mi", pkg, "-j"], capture_output=True, text=True).stdout
        cc = subprocess.run(["radon", "cc", pkg, "-j"], capture_output=True, text=True).stdout
        try: mij = json.loads(mi)
        except Exception: mij = {}
        try: ccj = json.loads(cc)
        except Exception: ccj = {}
        mivals = [v["mi"] for v in mij.values() if isinstance(v, dict)]
        comps = [b["complexity"] for f in ccj.values() if isinstance(f, list) for b in f]
        if not mivals: continue
        rows.append({"date": date, "tag": tag, "files": len(mivals),
                     "mean_mi": round(sum(mivals)/len(mivals), 1),
                     "avg_cc": round(sum(comps)/len(comps), 2) if comps else 0,
                     "blocks": len(comps)})

with open(os.path.join(OUT, "quality_history.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["date", "tag", "files", "mean_mi", "avg_cc", "blocks"])
    w.writeheader(); w.writerows(rows)

print(f"{'tag':<9}{'date':<12}{'files':>6}{'mean_MI':>9}{'avg_CC':>8}{'blocks':>8}")
for r in rows:
    print(f"{r['tag']:<9}{r['date']:<12}{r['files']:>6}{r['mean_mi']:>9}{r['avg_cc']:>8}{r['blocks']:>8}")
print(f"\nfirst {rows[0]['tag']}: MI {rows[0]['mean_mi']}, CC {rows[0]['avg_cc']}  ->  last {rows[-1]['tag']}: MI {rows[-1]['mean_mi']}, CC {rows[-1]['avg_cc']}")
