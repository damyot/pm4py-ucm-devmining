# -*- coding: utf-8 -*-
"""Build the prompt-free Period-2 results in ``results_period2/``.

Period 1 (the paper, v0.2.0 -> v0.7.4) stays frozen in ``results/``; nothing
there is rewritten. Run ``period2_extract.py`` first.

Outputs (all tracked, no prompt text, no paths, no commands):
  turns_labeled.csv        gid, session, ts, week, primary, flags, is_duplicate
  intent_distribution.csv  flag_distribution.csv
  turn_topic.csv           topic_by_intent.csv      (keyword concerns, as em_topics.py)
  summary.csv              headline measures: period 1 | period 2 | both
  commits_daily.csv  tags.csv  tests_history.csv  quality_history.csv
                           (git-derived, over the WHOLE history up to PERIOD2_REF)
  devlog.csv / .xes        Period-2 event log (same schema as results/devlog.*)
  devlog_all.csv / .xes    both periods, with an extra ``case:period`` attribute
"""
import os, re, csv, json, subprocess, tarfile, tempfile, datetime
from collections import Counter, defaultdict
import make_event_log as mel
import period2_labels as LP

HERE = os.path.dirname(os.path.abspath(__file__))
OUT1, OUT2 = os.path.join(HERE, "out"), os.path.join(HERE, "out_period2")
RES1, RES2 = os.path.join(HERE, "results"), os.path.join(HERE, "results_period2")
REPO = os.environ.get("PROJECT_REPO", r"C:\Users\jucmn\Claude\pm4py-ucm")
PKG = os.environ.get("PROJECT_PACKAGE", "pm4py_ucm")
REF1 = os.environ.get("PERIOD1_REF", "v0.7.4")
REF2 = os.environ.get("PERIOD2_REF", "v0.9.1")

NAME = {"feat": "feature", "fix": "fix", "refc": "refactor", "test": "test_qa", "dsgn": "design",
        "docs": "docs", "rel": "release_ops", "data": "data_analysis", "clar": "clarification",
        "meta": "meta_process", "other": "other(image/skill)", "intr": "interrupt"}
FLAG_NAME = {"ca": "corrects_agent", "cc": "cross_cutting", "rw": "rework", "sc": "scope_change",
             "ui": "user_incorrect"}
STEER = {"clarification", "meta_process"} | mel.NON_SUBSTANTIVE
# Period-1 headline values, as published in the paper (not recomputed here).
PAPER = {"sessions": 18, "raw_turns": 374, "substantive_turns": 317, "tool_actions": 10328,
         "active_hours": 65, "commits": 151, "releases": 20, "test_functions": 691, "test_files": 26}


def parse_labels(text):
    """'375 fix|376 rel cc|...' -> {375: ('fix', ['cc']), ...}"""
    lab = {}
    for tok in re.split(r"[|\n]", text):
        p = tok.split()
        if p: lab[int(p[0])] = (p[1], p[2:])
    return lab


def iso_week(ts):
    d = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).isocalendar()
    return f"{d[0]}-W{d[1]:02d}"


def labelled_rows(index, labels, excluded, drop):
    """Turn index + labels -> rows shaped like results/turns_labeled.csv.

    Replays (and dropped near-duplicates) are kept with is_duplicate=1 so the
    event-log join can discard the tool calls replayed along with them."""
    rows, n_dup = [], 0
    for t in index:
        if t["session"] in excluded: continue
        gid, dup = t["gid"], t["gid"] is None or t["gid"] in drop
        if dup:
            n_dup += 1
            src = labels.get(t["dup_of"] or gid)
            primary, flags, gid = (NAME[src[0]] if src else "duplicate"), [], f"dup{n_dup}"
        else:
            primary, flags = NAME[labels[gid][0]], labels[gid][1]
        rows.append({"gid": str(gid), "session": t["session"], "ts": t["ts"], "week": iso_week(t["ts"]),
                     "primary": primary, "flags": "|".join(flags), "is_duplicate": int(dup)})
    return rows


def substantive(rows):
    return [r for r in rows if not r["is_duplicate"] and r["primary"] not in mel.NON_SUBSTANTIVE]


def distributions(rows):
    sub = substantive(rows); n = len(sub)
    intent = Counter(r["primary"] for r in sub)
    flags = Counter(f for r in sub for f in r["flags"].split("|") if f)
    return n, intent, flags


def topic_patterns():
    """Reuse em_topics.py's keyword table without running its Period-1 analysis."""
    src = open(os.path.join(HERE, "em_topics.py"), encoding="utf-8").read().split("CODE2NAME")[0]
    ns = {"__file__": os.path.join(HERE, "em_topics.py")}
    exec(src, ns)
    return ns["PATS"]


def assign_topics(rows, texts, pats):
    """gid -> concern for topic-bearing turns (steering/housekeeping excluded)."""
    out = {}
    for r in substantive(rows):
        if r["primary"] in STEER: continue
        txt = texts.get(r["gid"], "").lower()
        best = max(((n, len(p.findall(txt))) for n, p in pats), key=lambda x: x[1])
        out[r["gid"]] = best[0] if best[1] > 0 else "other/uncategorised"
    return out


def wr(name, header, rows):
    with open(os.path.join(RES2, name), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(header); w.writerows(rows)


# ---- git-derived history --------------------------------------------------- #
def git(*a):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def git_history():
    daily = Counter(git("log", REF2, "--format=%ad", "--date=short").split())
    wr("commits_daily.csv", ["date", "commits"], sorted(daily.items()))
    tags = [l.split("\t") for l in git("for-each-ref", "--sort=creatordate", "--merged", REF2,
            "--format=%(refname:short)\t%(creatordate:short)", "refs/tags").splitlines()]
    wr("tags.csv", ["tag", "date"], tags)
    tests = []
    for line in git("log", REF2, "--reverse", "--format=%H|%ad", "--date=short", "--", "tests").splitlines():
        full, date = line.split("|"); files = funcs = 0
        for gl in git("grep", "-c", "def test_", full, "--", "tests").splitlines():
            p = gl.rsplit(":", 1)
            if len(p) == 2 and p[1].isdigit(): files += 1; funcs += int(p[1])
        tests.append([date, files, funcs])
    wr("tests_history.csv", ["date", "test_files", "test_funcs"], tests)
    quality = []
    for tag, date in tags:
        with tempfile.TemporaryDirectory() as td:
            tar = os.path.join(td, "a.tar")
            with open(tar, "wb") as fh:
                fh.write(subprocess.run(["git", "-C", REPO, "archive", tag, PKG, "--format=tar"],
                                        capture_output=True).stdout)
            with tarfile.open(tar) as t: t.extractall(td, filter="data")
            pkg = os.path.join(td, PKG)
            rj = lambda kind: json.loads(subprocess.run(["radon", kind, pkg, "-j"],
                                                         capture_output=True, text=True).stdout)
            mi, cc, raw = rj("mi"), rj("cc"), rj("raw")
            mv = [v["mi"] for v in mi.values() if isinstance(v, dict)]
            cs = [b["complexity"] for f in cc.values() if isinstance(f, list) for b in f]
            sloc = sum(v.get("sloc", 0) for v in raw.values() if isinstance(v, dict))
            quality.append([date, tag, len(mv), round(sum(mv) / len(mv), 1),
                            round(sum(cs) / len(cs), 2), len(cs), sloc])
    wr("quality_history.csv", ["date", "tag", "files", "mean_mi", "avg_cc", "blocks", "sloc"], quality)
    n1 = int(git("rev-list", "--count", REF1)); n2 = int(git("rev-list", "--count", f"{REF1}..{REF2}"))
    i1 = [t for t, _ in tags].index(REF1) + 1
    return {"commits": n2, "commits_p1": n1, "releases": len(tags) - i1,
            "test_functions": tests[-1][2], "test_files": tests[-1][1]}


# ---- event logs ------------------------------------------------------------ #
def event_logs(rows, topics, excluded):
    turns = [dict(r, flags=set(f for f in r["flags"].split("|") if f), is_duplicate=bool(r["is_duplicate"]))
             for r in rows]
    calls = [c for c in mel._rows(os.path.join(OUT2, "tool_calls.csv")) if c["session"] not in excluded]
    events, stats = mel.build_events(calls, turns, topics)
    mel.write_csv(events, os.path.join(RES2, "devlog.csv"))
    mel.write_xes(events, os.path.join(RES2, "devlog.xes"))
    flag_cols = ["case:" + name for name, _ in mel.FLAGS]
    both = [dict(e, **{c: int(e[c]) for c in flag_cols}, **{"case:period": 1})   # CSV gives strings
            for e in mel._rows(os.path.join(RES1, "devlog.csv"))]
    both += [dict(e, **{"case:period": 2}) for e in events]
    fields = mel.FIELDS + ["case:period"]
    with open(os.path.join(RES2, "devlog_all.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields); w.writeheader(); w.writerows(both)
    mel.write_xes(both, os.path.join(RES2, "devlog_all.xes"))
    return events, both, stats, len(calls)


def main():
    os.makedirs(RES2, exist_ok=True)
    index = json.load(open(os.path.join(OUT2, "turns_index.json"), encoding="utf-8"))
    labels, excluded = parse_labels(LP.L), set(LP.EXCLUDED_SESSIONS)
    rows = labelled_rows(index, labels, excluded, LP.DROP)
    wr("turns_labeled.csv", list(rows[0].keys()), [list(r.values()) for r in rows])

    n, intent, flags = distributions(rows)
    wr("intent_distribution.csv", ["primary", "count", "pct"],
       [[k, v, round(100 * v / n, 1)] for k, v in intent.most_common()])
    wr("flag_distribution.csv", ["flag", "count", "pct_of_real_turns"],
       [[FLAG_NAME[k], v, round(100 * v / n, 1)] for k, v in flags.most_common()])

    texts = {str(t["gid"]): t["text"] for t in
             json.load(open(os.path.join(OUT2, "turns_dedup.json"), encoding="utf-8"))}
    topics = assign_topics(rows, texts, topic_patterns())
    by_gid = {r["gid"]: r for r in rows}
    wr("turn_topic.csv", ["gid", "topic"], sorted(topics.items(), key=lambda x: int(x[0])))
    tc = defaultdict(Counter)
    for gid, tp in topics.items():
        r = by_gid[gid]; tc[tp]["n"] += 1; tc[tp][r["primary"]] += 1
        for f in r["flags"].split("|"):
            if f: tc[tp]["#" + f] += 1
    wr("topic_by_intent.csv", ["topic", "total", "fix", "feature", "pct_fix", "corrects_agent", "cross_cutting"],
       [[k, v["n"], v["fix"], v["feature"], round(100 * v["fix"] / v["n"]), v["#ca"], v["#cc"]]
        for k, v in sorted(tc.items(), key=lambda x: -x[1]["n"])])

    events, both, stats, raw_calls = event_logs(rows, topics, excluded)
    g = git_history()

    sess = [s for s in mel._rows(os.path.join(OUT2, "sessions.csv")) if s["session"] not in excluded]
    p1_ids = {s["session"] for s in mel._rows(os.path.join(OUT1, "sessions.csv"))} \
        if os.path.exists(os.path.join(OUT1, "sessions.csv")) else set()
    new = sum(1 for s in sess if s["session"] not in p1_ids)
    raw_turns = len(rows); active = sum(float(s["active_min"]) for s in sess) / 60
    P = PAPER
    summary = [
        ["sessions", P["sessions"], f"{new} new + {len(sess) - new} continued", P["sessions"] + new],
        ["raw human turns (incl. resume replays)", P["raw_turns"], raw_turns, P["raw_turns"] + raw_turns],
        ["substantive human turns", P["substantive_turns"], n, P["substantive_turns"] + n],
        ["agent tool actions (paper method, incl. replays)", P["tool_actions"], raw_calls, P["tool_actions"] + raw_calls],
        ["tool actions per raw turn", round(P["tool_actions"] / P["raw_turns"], 1), round(raw_calls / raw_turns, 1),
         round((P["tool_actions"] + raw_calls) / (P["raw_turns"] + raw_turns), 1)],
        ["active hours (gaps <= 10 min, per-session sum)", P["active_hours"], round(active, 1), round(P["active_hours"] + active)],
        ["commits", P["commits"], g["commits"], g["commits_p1"] + g["commits"]],
        ["releases", P["releases"], g["releases"], P["releases"] + g["releases"]],
        ["test functions at period end", P["test_functions"], g["test_functions"], g["test_functions"]],
        ["test files at period end", P["test_files"], g["test_files"], g["test_files"]],
        ["event-log cases", len({e["case:concept:name"] for e in both if e["case:period"] == 1}),
         len({e["case:concept:name"] for e in events}), len({e["case:concept:name"] for e in both})],
        ["event-log events", sum(1 for e in both if e["case:period"] == 1), len(events), len(both)],
    ]
    wr("summary.csv", ["measure", "period_1", "period_2", "both"], summary)

    print(f"Period 2: {len(sess)} sessions ({new} new), {raw_turns} raw turns, {n} substantive")
    for k, v in intent.most_common(): print(f"  {k:<16}{v:>4} {100 * v / n:5.1f}%")
    for k, v in flags.most_common(): print(f"  flag {FLAG_NAME[k]:<16}{v:>4} {100 * v / n:5.1f}%")
    print(f"Event log P2: {len({e['case:concept:name'] for e in events})} cases, {len(events):,} events "
          f"(from {raw_calls:,} raw calls; replays dropped {stats['dropped_duplicate']:,}, "
          f"unattributed {stats['unattributed']})")
    print(f"Event log both: {len({e['case:concept:name'] for e in both})} cases, {len(both):,} events")
    for row in summary: print("  ", row)
    print("Wrote", RES2)


if __name__ == "__main__":
    main()
