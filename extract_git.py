# -*- coding: utf-8 -*-
"""Extract git-based development metrics: commits, tags/releases, test growth.
Outputs: commits.csv, tags.csv, tests_over_time.csv

The module is import-safe: reading it runs no git commands and touches no files.
The parsing/aggregation helpers are pure functions of the raw ``git`` output, so
they can be unit-tested without a repository; ``main()`` wires them to a real
checkout (set ``PROJECT_REPO``)."""
import os, csv, subprocess, re
from collections import Counter, defaultdict

CONV = re.compile(r"^(feat|fix|docs|test|tests|refactor|chore|perf|build|ci|style|revert)(\(|:|!)", re.I)


def get_config(env=None):
    env = os.environ if env is None else env
    here = os.path.dirname(os.path.abspath(__file__))
    return {
        "repo": env.get("PROJECT_REPO", r"C:\Users\jucmn\Claude\pm4py-ucm"),
        "out": os.path.join(here, "out"),
        "results": os.path.join(here, "results"),
    }


def classify_commit_type(subject):
    """Map a commit subject to a conventional-commit type (tests -> test), else 'other'."""
    m = CONV.match(subject.strip())
    return m.group(1).lower().replace("tests", "test") if m else "other"


def is_test_path(path):
    """True if a repo path is a test file (tests/ dir at any depth, or test_*.py)."""
    return bool(path.startswith("tests/") or "/tests/" in path or re.search(r"test_.*\.py$", path))


def parse_commits(raw):
    """Parse ``git log --numstat`` output (records prefixed with @@@) into a
    chronological list of commit dicts with per-commit and test-only churn."""
    commits = []
    cur = None
    for line in raw.splitlines():
        if line.startswith("@@@"):
            if cur: commits.append(cur)
            h, date, author, subject = line[3:].split("\t", 3)
            cur = {"hash": h[:10], "date": date, "author": author, "subject": subject,
                   "type": classify_commit_type(subject),
                   "files": 0, "ins": 0, "dels": 0, "test_ins": 0, "test_dels": 0}
        elif line.strip() and cur:
            parts = line.split("\t")
            if len(parts) == 3:
                a, d, path = parts
                ai = int(a) if a.isdigit() else 0
                di = int(d) if d.isdigit() else 0
                cur["files"] += 1; cur["ins"] += ai; cur["dels"] += di
                if is_test_path(path):
                    cur["test_ins"] += ai; cur["test_dels"] += di
    if cur: commits.append(cur)
    commits.reverse()  # chronological
    return commits


def parse_tags(tagraw):
    """Parse ``git for-each-ref`` tag lines into [{tag, date}] (creation order)."""
    tags = []
    for line in tagraw.splitlines():
        if not line.strip(): continue
        name, date, obj = (line.split("\t") + ["", "", ""])[:3]
        tags.append({"tag": name, "date": date})
    return tags


def count_test_tree(tree_output):
    """From ``git ls-tree -r -l <tag> -- tests`` output, count .py files and bytes."""
    nfiles = nbytes = 0
    for line in tree_output.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[-1].endswith(".py"):
            nfiles += 1
            try: nbytes += int(parts[3])
            except Exception: pass
    return nfiles, nbytes


def count_code_py(names_output):
    """From ``git ls-tree -r --name-only <tag>`` output, count non-test .py files."""
    return sum(1 for p in names_output.splitlines()
               if p.endswith(".py") and not (p.startswith("tests/") or "/tests/" in p))


def summarize_by_type(commits):
    """Aggregate commit churn by conventional-commit type, count-descending."""
    by_type = defaultdict(lambda: {"count": 0, "ins": 0, "dels": 0, "test_ins": 0})
    for c in commits:
        b = by_type[c["type"]]
        b["count"] += 1; b["ins"] += c["ins"]; b["dels"] += c["dels"]; b["test_ins"] += c["test_ins"]
    return [[t, b["count"], b["ins"], b["dels"], b["test_ins"]]
            for t, b in sorted(by_type.items(), key=lambda x: -x[1]["count"])]


def daily_summary(commits):
    """Aggregate commit count and churn per calendar day, date-ascending."""
    daily = defaultdict(lambda: {"count": 0, "ins": 0, "dels": 0})
    for c in commits:
        d = daily[c["date"]]; d["count"] += 1; d["ins"] += c["ins"]; d["dels"] += c["dels"]
    return [[d, daily[d]["count"], daily[d]["ins"], daily[d]["dels"]] for d in sorted(daily)]


def main():
    cfg = get_config()
    REPO, OUT, RES = cfg["repo"], cfg["out"], cfg["results"]
    os.makedirs(OUT, exist_ok=True)

    def git(*args):
        return subprocess.run(["git", "-C", REPO, *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace").stdout

    # ---- commits with churn (numstat) ----
    raw = git("log", "--no-merges", "--pretty=format:@@@%H\t%ad\t%an\t%s", "--date=short", "--numstat")
    commits = parse_commits(raw)
    with open(os.path.join(OUT, "commits.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(commits[0].keys())); w.writeheader(); w.writerows(commits)

    # ---- tags / releases ----
    tagraw = git("for-each-ref", "--sort=creatordate",
                 "--format=%(refname:short)\t%(creatordate:short)\t%(objectname:short)", "refs/tags")
    tags = parse_tags(tagraw)
    with open(os.path.join(OUT, "tags.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["tag", "date"]); w.writeheader(); w.writerows(tags)

    # ---- test growth per tag (no checkout: ls-tree) ----
    rows = []
    for t in tags:
        nfiles, nbytes = count_test_tree(git("ls-tree", "-r", "-l", t["tag"], "--", "tests"))
        code_py = count_code_py(git("ls-tree", "-r", "--name-only", t["tag"]))
        rows.append({"tag": t["tag"], "date": t["date"], "test_files": nfiles,
                     "test_kb": round(nbytes / 1024, 1), "code_py_files": code_py})
    with open(os.path.join(OUT, "tests_over_time.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    # ---- prompt-free aggregates -> results/ (safe to commit) ----
    os.makedirs(RES, exist_ok=True)
    for fn, data, cols in [("tags.csv", tags, ["tag", "date"]),
                           ("tests_over_time.csv", rows, list(rows[0].keys()))]:
        with open(os.path.join(RES, fn), "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(data)
    with open(os.path.join(RES, "commit_summary.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["type", "count", "insertions", "deletions", "test_insertions"])
        w.writerows(summarize_by_type(commits))
    with open(os.path.join(RES, "commits_daily.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["date", "commits", "insertions", "deletions"])
        w.writerows(daily_summary(commits))

    # ---- headline ----
    tc = Counter(c["type"] for c in commits)
    print(f"Commits: {len(commits)}  span {commits[0]['date']} -> {commits[-1]['date']}")
    print("Commit types:", ", ".join(f"{k}={v}" for k, v in tc.most_common()))
    print(f"Total insertions:{sum(c['ins'] for c in commits):,}  deletions:{sum(c['dels'] for c in commits):,}")
    print(f"Test insertions:{sum(c['test_ins'] for c in commits):,}")
    print(f"Releases: {len(tags)}  ({tags[0]['tag']} {tags[0]['date']} -> {tags[-1]['tag']} {tags[-1]['date']})")
    print("Test files by release:", ", ".join(f"{r['tag']}:{r['test_files']}" for r in rows))
    print(f"Wrote CSVs to {OUT}")


if __name__ == "__main__":
    main()
