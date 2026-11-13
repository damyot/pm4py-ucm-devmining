# -*- coding: utf-8 -*-
"""Build a PM4Py-minable event log of the AI-assisted development itself.

    case  = one user turn (the request handed to the coding agent)
    event = one agent tool call executing that request
    time  = the tool call's timestamp (millisecond precision)

This answers "how does the agent execute a request?" and -- because the
interaction taxonomy travels along as *case* attributes -- lets you mine and
compare one process model per intent (feature vs. fix) or per flag
(corrects_agent true vs. false).

Granularity is deliberately preserved: ``concept:name`` carries the coarse,
mining-friendly activity while ``tool`` keeps the original 40+ tool name, so the
analyst chooses the abstraction level at analysis time (e.g. with PM4Py-UCM's
activity-renaming map).

Privacy: raw tool targets (absolute paths, shell commands) are NEVER emitted --
only a derived ``artifact_type`` classification. The resulting log is
prompt-free and safe to publish.

Inputs (produced by the other scripts in this repository):
  out/tool_calls.csv        session, label, ts, tool, target, model
  results/turns_labeled.csv gid, session, ts, week, primary, flags, is_duplicate
  results/turn_topic.csv    gid, topic
Outputs:
  results/devlog.csv        the event log (flat, prompt-free)
  results/devlog.xes        the same log in XES (requires pm4py)

Duplicate turns (exact replays created by session resumes) are dropped, together
with the tool calls attributed to them. Interrupt/attachment turns are KEPT but
labelled, so filtering ``primary`` to exclude ``interrupt`` and
``other(image/skill)`` reproduces the study's 317-turn set exactly.
"""
import os, csv, re

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
RES = os.path.join(HERE, "results")

# Turn categories that are not substantive requests (kept, but labelled).
NON_SUBSTANTIVE = {"interrupt", "other(image/skill)"}

# ---- activity abstraction ------------------------------------------------- #
EXPLORE = {"Read", "Grep", "Glob", "ToolSearch", "NotebookRead", "WebFetch", "WebSearch"}
EDIT = {"Edit", "Write", "NotebookEdit"}
SHELL = {"Bash", "PowerShell"}
PLAN = {"TaskCreate", "TaskUpdate", "TaskGet", "TaskList", "TaskOutput", "TaskStop",
        "Task", "TodoWrite", "ExitPlanMode", "EnterPlanMode", "Monitor"}
ASK = {"AskUserQuestion"}
DELEGATE = {"Agent", "Skill", "SendMessage"}

_TEST_RE = re.compile(r"\b(pytest|unittest|tox|nose)\b", re.I)
_VCS_RE = re.compile(r"\bgit\b", re.I)


def shell_kind(command):
    """Classify a shell command: running tests, version control, or other."""
    c = command or ""
    if _TEST_RE.search(c): return "TEST"
    if _VCS_RE.search(c): return "VCS"
    return "SHELL"


def coarse_activity(tool, target=""):
    """Map a raw tool name to the coarse, mining-friendly activity alphabet.

    Shell tools are split by what they actually run, because Bash/PowerShell
    alone account for a quarter of all events and lumping them together would
    hide the edit -> test -> fix loop."""
    t = tool or ""
    if t in SHELL: return shell_kind(target)
    if t in EXPLORE: return "EXPLORE"
    if t in EDIT: return "EDIT"
    if t in PLAN: return "PLAN"
    if t in ASK: return "ASK"
    if t in DELEGATE: return "DELEGATE"
    if t.startswith("mcp__Claude_Browser__") or t.startswith("mcp__claude-in-chrome__"):
        return "BROWSE"
    if t.startswith("mcp__ccd_session"): return "PLAN"
    return "OTHER"


# ---- artifact classification (privacy-preserving: no paths are emitted) ---- #
def artifact_type(target):
    """Classify what a tool acted on, from its (never emitted) target string."""
    p = (target or "").strip().replace("\\", "/").lower()
    if not p: return ""
    if "tests/" in p or "/test_" in p or p.startswith("test_") or p.endswith("_test.py"):
        return "test"
    if p.endswith(".ipynb"): return "notebook"
    if p.endswith((".md", ".rst", ".tex", ".txt")) or "docs/" in p or "readme" in p:
        return "doc"
    if p.endswith((".toml", ".cfg", ".ini", ".yml", ".yaml")): return "config"
    if p.endswith((".html", ".css", ".js", ".svg")): return "web"
    if p.endswith((".csv", ".xes", ".xml", ".jucm", ".zip", ".json", ".png")): return "data"
    if p.endswith(".py"): return "source"
    return ""


# ---- loading -------------------------------------------------------------- #
def _rows(path):
    with open(path, "r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def load_turns(path):
    """Load labelled turns, newest-last per session, with flags split out."""
    turns = []
    for r in _rows(path):
        flags = set(f for f in (r.get("flags") or "").split("|") if f)
        turns.append({"gid": r["gid"], "session": r["session"], "ts": r["ts"],
                      "week": r.get("week", ""), "primary": r.get("primary", ""),
                      "flags": flags, "is_duplicate": r.get("is_duplicate") == "1"})
    return turns


def load_topics(path):
    return {r["gid"]: r["topic"] for r in _rows(path)}


def index_turns_by_session(turns):
    """session -> list of turns sorted by timestamp (for the temporal join)."""
    by = {}
    for t in turns:
        by.setdefault(t["session"], []).append(t)
    for v in by.values():
        v.sort(key=lambda t: t["ts"])
    return by


def find_turn(session_turns, ts):
    """The most recent turn at or before ts (None if the call precedes them all).

    Timestamps are ISO-8601 UTC with a fixed shape, so string ordering is
    chronological and no parsing is needed."""
    found = None
    for t in session_turns:
        if t["ts"] <= ts: found = t
        else: break
    return found


# ---- log construction ----------------------------------------------------- #
FIELDS = ["case:concept:name", "concept:name", "tool", "time:timestamp",
          "org:resource", "lifecycle:transition", "artifact_type", "agent_model",
          "case:primary_intent", "case:concern", "case:session", "case:worktree",
          "case:week", "case:corrects_agent", "case:cross_cutting", "case:rework",
          "case:scope_change", "case:user_incorrect"]

FLAGS = [("corrects_agent", "ca"), ("cross_cutting", "cc"), ("rework", "rw"),
         ("scope_change", "sc"), ("user_incorrect", "ui")]


def build_events(tool_calls, turns, topics):
    """Join tool calls onto their originating turn. Returns (events, stats)."""
    by_session = index_turns_by_session(turns)
    events = []
    stats = {"unattributed": 0, "dropped_duplicate": 0}
    for tc in tool_calls:
        session_turns = by_session.get(tc["session"], [])
        turn = find_turn(session_turns, tc["ts"])
        if turn is None:
            stats["unattributed"] += 1      # tool call precedes the session's first turn
            continue
        if turn["is_duplicate"]:
            stats["dropped_duplicate"] += 1  # replayed turn: not real work
            continue
        row = {
            "case:concept:name": turn["gid"],
            "concept:name": coarse_activity(tc["tool"], tc.get("target", "")),
            "tool": tc["tool"],
            "time:timestamp": tc["ts"],
            "org:resource": "agent",
            "lifecycle:transition": "complete",
            "artifact_type": artifact_type(tc.get("target", "")),
            "agent_model": tc.get("model", ""),
            "case:primary_intent": turn["primary"],
            "case:concern": topics.get(turn["gid"], ""),
            "case:session": turn["session"],
            "case:worktree": tc.get("label", ""),
            "case:week": turn["week"],
        }
        for name, code in FLAGS:
            row["case:" + name] = int(code in turn["flags"])
        events.append(row)
    events.sort(key=lambda e: (e["case:concept:name"].zfill(6), e["time:timestamp"]))
    return events, stats


def write_csv(events, path):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS); w.writeheader(); w.writerows(events)


def write_xes(events, path):
    """Convert to XES via pm4py. Returns True on success, False if unavailable."""
    try:
        import pandas as pd, pm4py
    except ImportError:
        return False
    df = pd.DataFrame(events)
    df["time:timestamp"] = pd.to_datetime(df["time:timestamp"], format="ISO8601", utc=True)
    pm4py.write_xes(pm4py.convert_to_event_log(df), path)
    return True


def main():
    turns = load_turns(os.path.join(RES, "turns_labeled.csv"))
    topics = load_topics(os.path.join(RES, "turn_topic.csv"))
    tool_calls = _rows(os.path.join(OUT, "tool_calls.csv"))
    events, stats = build_events(tool_calls, turns, topics)
    os.makedirs(RES, exist_ok=True)
    csv_path = os.path.join(RES, "devlog.csv")
    write_csv(events, csv_path)
    xes_ok = write_xes(events, os.path.join(RES, "devlog.xes"))

    # ---- headline ----
    cases = {e["case:concept:name"] for e in events}
    substantive = {e["case:concept:name"] for e in events
                   if e["case:primary_intent"] not in NON_SUBSTANTIVE}
    acts = {}
    for e in events: acts[e["concept:name"]] = acts.get(e["concept:name"], 0) + 1
    dup_turns = sum(1 for t in turns if t["is_duplicate"])
    print(f"Cases (turns with >=1 tool call): {len(cases)}   Events: {len(events):,}")
    print(f"  of which substantive (excl. {'/'.join(sorted(NON_SUBSTANTIVE))}): {len(substantive)}")
    print(f"Duplicate turns removed: {dup_turns} "
          f"({stats['dropped_duplicate']:,} events); unattributed events: {stats['unattributed']}")
    print(f"Activity alphabet: {len(acts)} coarse / "
          f"{len({e['tool'] for e in events})} raw tools")
    print("  " + ", ".join(f"{k}={v}" for k, v in sorted(acts.items(), key=lambda x: -x[1])))
    print(f"Wrote {csv_path}" + (" and results/devlog.xes" if xes_ok
                                 else "  (XES skipped: pm4py not installed)"))


if __name__ == "__main__":
    main()
