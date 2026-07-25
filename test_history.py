# -*- coding: utf-8 -*-
"""Full-history test-suite growth: for every commit that touched tests/, count
test files and test functions (def test_) at that commit. Covers the whole
history from the first commit (not just from the first release tag).
Output: results/tests_history.csv (prompt-free)."""
import subprocess, os, csv
REPO = os.environ.get("PROJECT_REPO", r"C:\Users\jucmn\Claude\pm4py-ucm")
RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(RES, exist_ok=True)

def git(*a):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout

# tag date lookup
tagmap = {}
for line in git("for-each-ref", "--format=%(objectname:short)\t%(refname:short)", "refs/tags").splitlines():
    if "\t" in line:
        obj, name = line.split("\t"); tagmap[obj] = name

# commits that touched tests/, chronological
log = git("log", "--reverse", "--format=%H|%h|%ad", "--date=short", "--", "tests")
rows = []
for line in log.splitlines():
    if "|" not in line: continue
    full, short, date = line.split("|", 2)
    g = git("grep", "-c", "def test_", full, "--", "tests")
    files = funcs = 0
    for gl in g.splitlines():
        parts = gl.rsplit(":", 1)
        if len(parts) == 2 and parts[1].isdigit():
            files += 1; funcs += int(parts[1])
    rows.append({"date": date, "commit": short, "test_files": files,
                 "test_funcs": funcs, "tag": tagmap.get(short, "")})

with open(os.path.join(RES, "tests_history.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["date", "commit", "test_files", "test_funcs", "tag"])
    w.writeheader(); w.writerows(rows)

print(f"test-touching commits: {len(rows)}   span {rows[0]['date']} -> {rows[-1]['date']}")
print(f"FIRST ({rows[0]['date']}, {rows[0]['commit']}): {rows[0]['test_files']} files, {rows[0]['test_funcs']} test functions")
print(f"LAST  ({rows[-1]['date']}, {rows[-1]['commit']}): {rows[-1]['test_files']} files, {rows[-1]['test_funcs']} test functions")
print("\nAt release tags:")
for r in rows:
    if r["tag"]:
        print(f"  {r['tag']:<8} {r['date']}  {r['test_files']:>3} files  {r['test_funcs']:>4} funcs")
