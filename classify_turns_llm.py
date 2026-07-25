# -*- coding: utf-8 -*-
"""LLM-assisted, context-aware classifier for user turns (reusable artefact).

Runs a small, cheap model over each user turn *with local context* (the previous
and next user turn in the same session) to assign one primary intent and any of
five cross-cutting flags, plus a one-line rationale and a confidence.

Requires: pip install anthropic  and  ANTHROPIC_API_KEY in the environment.
Output: out/user_turns_labeled_llm.jsonl  (resumable; skips already-labelled gids)

This classifier is deliberately model-agnostic and prompt-transparent so the
labelling can be audited and reproduced. A hand-validated sample (see
analysis/validate.py) reports agreement with human labels.
"""
import os, json, sys

MODEL = os.environ.get("CLASSIFY_MODEL", "claude-haiku-4-5-20251001")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

TAXONOMY = """
PRIMARY INTENT (choose exactly one):
- feature        : add new capability / field / view
- fix            : report or repair a defect / wrong behaviour
- refactor       : restructure / simplify / rename, no behaviour change
- test_qa        : tests, coverage, oracles, test plan, quality assurance
- design         : options / architecture / planning discussion (pre-code)
- docs           : README, docstrings, tutorials, diagrams, papers
- release_ops    : versioning, packaging, PyPI, deploy, CI, git operations
- data_analysis  : running the tool / mining logs / inspecting outputs / notebooks
- clarification  : short answer/approval/redirect to the agent ("yes", "continue")
- meta_process   : memory, session setup, plan housekeeping

CROSS-CUTTING FLAGS (zero or more):
- user_incorrect : the user's own request/assumption here was later shown wrong,
                   or the user retracts/concedes ("you're right", "never mind")
- corrects_agent : the user is correcting an agent mistake/hallucination/regression
- rework         : revisiting work previously considered done
- scope_change   : changes an earlier requirement ("instead", "no longer", "drop")
- cross_cutting  : asks to propagate a change across auxiliary artefacts for
                   consistency (README, test count/classification, notebooks,
                   project save/load schema, exporters, class diagram)
"""

SYS = ("You classify a single USER turn from a software-development chat log. "
       "Use the taxonomy exactly. Consider the provided previous/next turns only "
       "as context for the flags (especially user_incorrect and corrects_agent). "
       "Return STRICT JSON: {\"primary\":\"...\",\"flags\":[...],"
       "\"confidence\":0.0-1.0,\"rationale\":\"<=15 words\"}.\n" + TAXONOMY)

def main():
    try:
        import anthropic
    except ImportError:
        sys.exit("pip install anthropic")
    client = anthropic.Anthropic()
    turns = [json.loads(l) for l in open(os.path.join(OUT, "user_turns.jsonl"), encoding="utf-8")]
    turns.sort(key=lambda t: (t["session"], t["ts"]))
    # group for context
    by_sess = {}
    for t in turns:
        by_sess.setdefault(t["session"], []).append(t)
    done = set()
    outpath = os.path.join(OUT, "user_turns_labeled_llm.jsonl")
    if os.path.exists(outpath):
        for l in open(outpath, encoding="utf-8"):
            try: done.add(json.loads(l)["gid"])
            except Exception: pass
    gid = 0
    with open(outpath, "a", encoding="utf-8") as w:
        for sess, ts in by_sess.items():
            for i, t in enumerate(ts):
                gid += 1
                if gid in done: continue
                prev = ts[i-1]["text"][:400] if i > 0 else ""
                nxt = ts[i+1]["text"][:400] if i+1 < len(ts) else ""
                user = (f"PREVIOUS TURN: {prev}\n\nTHIS TURN: {t['text'][:1600]}\n\n"
                        f"NEXT TURN: {nxt}")
                msg = client.messages.create(model=MODEL, max_tokens=200,
                        system=SYS, messages=[{"role": "user", "content": user}])
                raw = msg.content[0].text.strip()
                try:
                    lab = json.loads(raw[raw.find("{"):raw.rfind("}")+1])
                except Exception:
                    lab = {"primary": "other", "flags": [], "confidence": 0.0, "rationale": "parse_fail"}
                lab.update({"gid": gid, "session": sess, "ts": t["ts"]})
                w.write(json.dumps(lab, ensure_ascii=False) + "\n"); w.flush()
                print(f"[{gid}] {lab.get('primary')} {lab.get('flags')}")
    print("done ->", outpath)

if __name__ == "__main__":
    main()
