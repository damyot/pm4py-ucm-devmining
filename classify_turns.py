# -*- coding: utf-8 -*-
"""First-pass, transparent rule-based classifier for user turns.
Emits user_turns_labeled.csv with primary intent, cross-cutting flags, and a
weekly temporal breakdown. This is a PROVISIONAL pass meant to be refined by an
LLM-assisted classifier and validated on a hand-labelled sample."""
import os, json, csv, re, datetime
from collections import Counter, defaultdict

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

def kw(*words):
    return re.compile(r"(?<![a-z])(" + "|".join(re.escape(w) for w in words) + r")", re.I)

PRIMARY = [
    ("fix",           kw("fix", "bug", "broken", "error", "fails", "failing", "doesn't work",
                          "not working", "crash", "regression", "traceback", "exception",
                          "still shows", "still fails", "wrong output", "incorrect result")),
    ("test_qa",       kw("test", "tests", "coverage", "pytest", "unittest", "oracle",
                          "assertion", "test plan", "quality assurance", "qa ")),
    ("release_ops",   kw("release", "version", "bump", "tag", "pypi", "pip install", "deploy",
                          "streamlit cloud", "ci ", "publish", "changelog", "push to github", "merge the")),
    ("docs",          kw("readme", "documentation", "docstring", "tutorial", "class diagram",
                          "document ", "write docs")),
    ("refactor",      kw("refactor", "clean up", "cleanup", "simplify", "rename", "reorganize",
                          "restructure", "dedupe", "remove dead", "tidy")),
    ("design",        kw("design", "architecture", "approach", "trade-off", "tradeoff", "propose",
                          "how should", "options", "strategy", "spec", "plan for", "think about")),
    ("data_analysis", kw("event log", "notebook", "evaluate", "mine ", "dataset", "xes", "inspect",
                          "run it on", "statistics on", "results for", "try it on")),
    ("meta_process",  kw("read the memory", "the plan", "follow-up session", "resume", "housekeeping",
                          "memory file", "session")),
    ("feature",       kw("add", "implement", "support", "new feature", "enable", "introduce", "extend",
                          "also want", "generate", "create a", "i'd like", "would like", "can we",
                          "let's add", "build a")),
]
AFFIRM = re.compile(r"^\s*(yes|yep|ok|okay|sure|proceed|go ahead|continue|do it|sounds good|"
                    r"perfect|great|thanks|please do|correct|right)\b", re.I)

FLAGS = {
    "cross_cutting": kw("readme", "notebook", ".ipynb", "save/load", "saving", "loading", "persist",
                        "serialization", "serialize", "round-trip", "in sync", "keep consistent",
                        "consistent", "propagate", "reflect the", "also update", "don't forget",
                        "test count", "class diagram", "exporter", "everywhere", "across the"),
    "corrects_agent": kw("that's wrong", "this is wrong", "you missed", "you forgot", "you broke",
                         "you removed", "you should have", "not what i asked", "you introduced",
                         "revert your", "you made a mistake"),
    "rework":        kw("again", "still", "redo", "revert", "undo", "back to", "reintroduce",
                        "broke it", "once more"),
    "scope_change":  kw("instead", "actually", "rather than", "no longer", "drop the", "let's not",
                        "change it to", "on second thought", "forget the"),
    "user_incorrect": kw("my mistake", "i was wrong", "you're right", "you are right", "never mind",
                         "nevermind", "ignore that", "scratch that", "my bad", "oops", "disregard",
                         "i confused", "i mixed up"),
}

def classify(text):
    t = text.lower()
    if len(text.strip()) < 30 and AFFIRM.search(text):
        primary = "clarification"
    else:
        scores = {name: len(pat.findall(t)) for name, pat in PRIMARY}
        best = max(scores.items(), key=lambda x: x[1])
        primary = best[0] if best[1] > 0 else ("clarification" if len(text) < 60 else "other")
    flags = [name for name, pat in FLAGS.items() if pat.search(t)]
    return primary, flags

def isoweek(ts):
    try:
        d = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
        y, w, _ = d.isocalendar(); return f"{y}-W{w:02d}"
    except Exception:
        return "?"

rows, prim_ct, flag_ct = [], Counter(), Counter()
weekly = defaultdict(lambda: Counter())
with open(os.path.join(OUT, "user_turns.jsonl"), "r", encoding="utf-8") as fh:
    for line in fh:
        t = json.loads(line)
        primary, flags = classify(t["text"])
        prim_ct[primary] += 1
        for f in flags: flag_ct[f] += 1
        wk = isoweek(t["ts"])
        weekly[wk][primary] += 1
        for f in flags: weekly[wk]["flag_" + f] += 1
        rows.append({"session": t["session"], "ts": t["ts"], "week": wk,
                     "primary": primary, "flags": "|".join(flags),
                     "chars": t["chars"], "preview": t["text"][:140].replace("\n", " ")})

with open(os.path.join(OUT, "user_turns_labeled.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

N = len(rows)
print(f"Classified {N} user turns (PROVISIONAL rule-based pass)\n")
print("Primary intent:")
for k, v in prim_ct.most_common():
    print(f"  {k:<16} {v:>4}  ({100*v/N:4.1f}%)")
print("\nCross-cutting flags (non-exclusive):")
for k, v in flag_ct.most_common():
    print(f"  {k:<16} {v:>4}  ({100*v/N:4.1f}%)")
print("\nWeekly fix / feature / cross_cutting:")
for wk in sorted(weekly):
    c = weekly[wk]
    print(f"  {wk}: feat={c['feature']:>2} fix={c['fix']:>2} test={c['test_qa']:>2} "
          f"cross_cutting={c['flag_cross_cutting']:>2}")
print(f"\nWrote user_turns_labeled.csv to {OUT}")
