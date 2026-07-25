# -*- coding: utf-8 -*-
"""Produce a compact, context-preserving review file of all user turns for
manual / LLM classification. Groups by session in chronological order so that
retraction / correction context (turn N -> N+1) is visible."""
import os, json, datetime
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
turns = [json.loads(l) for l in open(os.path.join(OUT, "user_turns.jsonl"), encoding="utf-8")]

def sk(t):
    return (t["ts"], )
# sort by session then timestamp
turns.sort(key=lambda t: (t["session"], t["ts"]))
lines, gid = [], 0
cur = None
for t in turns:
    if t["session"] != cur:
        cur = t["session"]; lines.append(f"\n########## SESSION {cur} ##########")
    gid += 1
    txt = " ".join(t["text"].split())
    if len(txt) > 700: txt = txt[:700] + " …[+%d chars]" % (len(txt) - 700)
    ts = t["ts"][:16].replace("T", " ")
    lines.append(f"[{gid}] {ts} ({t['chars']}c) {txt}")
open(os.path.join(OUT, "turns_for_review.txt"), "w", encoding="utf-8").write("\n".join(lines))
# also emit an index mapping gid -> (session, ts) so labels can be joined back
idx = []
gid = 0
for t in turns:
    gid += 1
    idx.append({"gid": gid, "session": t["session"], "ts": t["ts"], "chars": t["chars"]})
json.dump(idx, open(os.path.join(OUT, "turn_index.json"), "w", encoding="utf-8"))
print("wrote turns_for_review.txt and turn_index.json;", gid, "turns")
