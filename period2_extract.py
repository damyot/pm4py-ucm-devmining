# -*- coding: utf-8 -*-
"""Period-2 extraction (after the paper's frozen corpus).

The paper's corpus (Period 1) ends with release v0.7.4; its text-bearing
derivatives are frozen in ``out/`` and are NOT regenerated here, because some of
the original transcripts are no longer on disk. This script reads only what
happened AFTER the Period-1 cutoff and writes it to ``out_period2/`` (git-ignored,
text-bearing):

  sessions.csv, user_turns.*, tool_calls.csv   same shape as ``out/``
  turns_index.json   every raw turn (session, ts, label, gid, dup_of) -- no text

De-duplication follows the paper: a turn whose exact text already occurred
(earlier in Period 2, or anywhere in Period 1) is a resume/fork replay. Unique
turns are numbered from 375, continuing the Period-1 ``gid`` sequence (1-374).
"""
import os, json, glob
import extract_claude_sessions as X

HERE = os.path.dirname(os.path.abspath(__file__))
CUTOFF = os.environ.get("PERIOD2_CUTOFF", "2026-07-23T00:52:14")  # last Period-1 record
FIRST_GID = 375
OUT1 = os.path.join(HERE, "out")
OUT2 = os.path.join(HERE, "out_period2")


def after_cutoff(lines, cutoff=CUTOFF):
    """Keep main-thread transcript records stamped after the cutoff."""
    keep = []
    for line in lines:
        try: r = json.loads(line)
        except Exception: continue
        ts = r.get("timestamp")
        if ts and ts[:19] > cutoff and not r.get("isSidechain"):
            keep.append(line)
    return keep


def number_turns(turns, known_texts, first_gid=FIRST_GID):
    """Assign gids to unique turns (chronological); mark replays with dup_of.

    Returns the index rows (no text). ``dup_of`` is the gid of the first
    occurrence, or 0 when the text was already present in Period 1."""
    first = {}
    index, gid = [], first_gid
    for t in sorted(turns, key=lambda t: t["ts"]):
        row = {"session": t["session"], "label": t["label"], "ts": t["ts"]}
        if t["text"] in known_texts:
            row.update(gid=None, dup_of=0)
        elif t["text"] in first:
            row.update(gid=None, dup_of=first[t["text"]])
        else:
            first[t["text"]] = gid
            row.update(gid=gid, dup_of=None)
            t["gid"] = gid
            gid += 1
        index.append(row)
    return index


def main():
    cfg = X.get_config()
    sessions, turns, tcs = [], [], []
    for d in glob.glob(cfg["project_glob"]):
        if not os.path.isdir(d) or "devmining" in os.path.basename(d): continue
        for f in glob.glob(os.path.join(d, "*.jsonl")):
            sid = os.path.basename(f)[:8]
            if sid in cfg["exclude"]: continue
            with open(f, encoding="utf-8", errors="replace") as fh:
                keep = after_cutoff(fh)
            if not keep: continue
            s, t, c = X.process_transcript(keep, sid, X.folder_label(d))
            sessions.append(s); turns += t; tcs += c
    sessions.sort(key=lambda s: s["start"])
    known = set()
    p1 = os.path.join(OUT1, "user_turns.jsonl")
    if os.path.exists(p1):
        with open(p1, encoding="utf-8") as fh:
            known = {json.loads(l)["text"] for l in fh}
    index = number_turns(turns, known)
    X.write_outputs(OUT2, sessions, turns, tcs)
    with open(os.path.join(OUT2, "turns_index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh)
    uniq = [t for t in sorted(turns, key=lambda t: t["ts"]) if "gid" in t]
    with open(os.path.join(OUT2, "turns_dedup.json"), "w", encoding="utf-8") as fh:
        json.dump(uniq, fh, ensure_ascii=False)
    X.print_headline(sessions, tcs, OUT2)
    print(f"Raw turns: {len(turns)}  unique: {len(uniq)} (gid {FIRST_GID}-{FIRST_GID + len(uniq) - 1})")


if __name__ == "__main__":
    main()
