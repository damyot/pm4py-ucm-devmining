# -*- coding: utf-8 -*-
"""Extract structured development events from Claude Code .jsonl transcripts.
Outputs: sessions.csv, user_turns.csv (+ .jsonl full text), tool_calls.csv

Connect it to ANOTHER project via environment variables (defaults reproduce the
PM4Py-UCM study):
  CLAUDE_PROJECTS_DIR  Claude Code's transcript store. Claude Code keeps one
                       sub-folder per working directory under `~/.claude/projects`,
                       named by that absolute path with `/` `\\` `:` replaced by `-`
                       (e.g. `C--Users-you-Code-myproject`). Git worktrees appear as
                       sibling folders whose name contains `worktrees-`.
                       Default: `<home>/.claude/projects`.
  PROJECT_KEYWORD      Substring shared by your project's folder name(s); the tool
                       analyses `<CLAUDE_PROJECTS_DIR>/*<PROJECT_KEYWORD>*` (main
                       checkout + any worktrees). Default: `pm4py-ucm`.
  EXCLUDE_SESSIONS     Comma-separated session ids (first 8 chars of the `.jsonl`
                       filename) to drop (off-topic or stub sessions). Default: the
                       three excluded in the study.

The module is import-safe: reading it triggers no filesystem access. Every helper
below is a pure function; run the extraction by executing the module (``main()``).
"""
import os, json, glob, csv, datetime, re

_DATE_SUFFIX = re.compile(r"-20\d{6}$")  # trailing release date of a full model id
IDLE_GAP = 600  # seconds; gaps longer than this are treated as idle (not active work)


def get_config(env=None):
    """Resolve runtime configuration from the environment (no side effects)."""
    env = os.environ if env is None else env
    projects = env.get(
        "CLAUDE_PROJECTS_DIR",
        os.path.join(os.path.expanduser("~"), ".claude", "projects"))
    keyword = env.get("PROJECT_KEYWORD", "pm4py-ucm")
    exclude = set(s for s in env.get(
        "EXCLUDE_SESSIONS", "c2155e3c,708b2198,0445ab88").split(",") if s)
    return {
        "projects": projects,
        "keyword": keyword,
        "project_glob": os.path.join(projects, f"*{keyword}*"),
        "exclude": exclude,
        "out": os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"),
    }


def folder_label(d):
    """Label a project folder: a named git worktree, or the main checkout."""
    b = os.path.basename(d)
    if "worktrees-" in b: return "wt:" + b.split("worktrees-", 1)[1]
    return "main"


def blocks_text(content):
    """Return (assistant/user visible text, list of tool_use dicts, is_tool_result_only)."""
    txt, tools, has_tool_result, has_real_text = [], [], False, False
    if isinstance(content, str):
        return content, [], False, bool(content.strip())
    if isinstance(content, list):
        for c in content:
            if not isinstance(c, dict):
                if isinstance(c, str): txt.append(c); has_real_text = True
                continue
            t = c.get("type")
            if t == "text":
                txt.append(c.get("text", "")); has_real_text = bool(c.get("text", "").strip())
            elif t == "tool_use":
                tools.append({"name": c.get("name"), "input": c.get("input", {})})
            elif t == "tool_result":
                has_tool_result = True
    return " ".join(txt).strip(), tools, (has_tool_result and not has_real_text), has_real_text


def is_substantive_turn(text, tool_only, real):
    """A user message counts as a substantive turn only if it carries real visible
    text that is not a tool result and not a harness/system control message (which
    Claude Code encodes as an XML-ish ``<...>`` payload)."""
    return bool(real and not tool_only and text and not text.startswith("<"))


def tool_target(name, inp):
    if not isinstance(inp, dict): return ""
    for k in ("file_path", "path", "command", "pattern", "url", "prompt", "notebook_path"):
        if k in inp and isinstance(inp[k], str):
            v = inp[k].replace("\n", " ")
            return (v[:90])
    return ""


def parse_ts(ts):
    if not ts: return None
    try: return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception: return None


def active_minutes(recs_ts, idle_gap=IDLE_GAP):
    """Sum inter-record gaps that are <= idle_gap seconds; return minutes."""
    active = 0.0
    for a, b in zip(recs_ts, recs_ts[1:]):
        g = (b - a).total_seconds()
        if g <= idle_gap: active += g
    return active / 60


def short_model(m):
    """Collapse a full model id (e.g. claude-opus-4-8-20260101) to a short label.
    Only a trailing date is stripped, so minor versions such as fable-5-2 survive."""
    return _DATE_SUFFIX.sub("", (m or "").replace("claude-", ""))


def normalize_models(models):
    """Collapse full model ids (e.g. claude-opus-4-8-20260101) to short labels."""
    return {short_model(k): v for k, v in models.items()}


def process_transcript(lines, sid, label, idle_gap=IDLE_GAP):
    """Parse one transcript (an iterable of raw JSON lines) into
    (session_dict, turns_list, tool_calls_list). Pure: no I/O."""
    recs_ts, models = [], {}
    n_user_turns = n_assistant = n_tool = 0
    tok = {"in": 0, "out": 0, "cache_r": 0, "cache_w": 0}
    tools_by = {}
    turn_i = 0
    turns, tool_calls = [], []
    for line in lines:
        line = line.strip()
        if not line: continue
        try: r = json.loads(line)
        except Exception: continue
        ts = parse_ts(r.get("timestamp"))
        if ts: recs_ts.append(ts)
        msg = r.get("message")
        if not isinstance(msg, dict):
            continue
        role = msg.get("role")
        if role == "assistant":
            n_assistant += 1
            m = msg.get("model")
            if m: models[m] = models.get(m, 0) + 1
            u = msg.get("usage") or {}
            tok["in"] += u.get("input_tokens", 0) or 0
            tok["out"] += u.get("output_tokens", 0) or 0
            tok["cache_r"] += u.get("cache_read_input_tokens", 0) or 0
            tok["cache_w"] += u.get("cache_creation_input_tokens", 0) or 0
            _, tools, _, _ = blocks_text(msg.get("content"))
            for tl in tools:
                n_tool += 1
                nm = tl["name"] or "?"
                tools_by[nm] = tools_by.get(nm, 0) + 1
                tool_calls.append([sid, label, r.get("timestamp", ""), nm,
                                   tool_target(nm, tl["input"]), short_model(m)])
        elif role == "user":
            text, _, tool_only, real = blocks_text(msg.get("content"))
            if is_substantive_turn(text, tool_only, real):
                turn_i += 1; n_user_turns += 1
                turns.append({"session": sid, "label": label,
                              "ts": r.get("timestamp", ""), "turn": turn_i,
                              "chars": len(text), "text": text})
    recs_ts.sort()
    start, end = (recs_ts[0], recs_ts[-1]) if recs_ts else (None, None)
    wall = (end - start).total_seconds() / 60 if start and end else 0
    active = active_minutes(recs_ts, idle_gap)
    session = {"session": sid, "label": label,
               "start": start.isoformat() if start else "",
               "end": end.isoformat() if end else "",
               "wall_min": round(wall, 1), "active_min": round(active, 1),
               "user_turns": n_user_turns, "assistant_msgs": n_assistant,
               "tool_calls": n_tool, "tools": json.dumps(tools_by),
               "models": json.dumps(normalize_models(models)),
               "tok_in": tok["in"], "tok_out": tok["out"],
               "tok_cache_read": tok["cache_r"], "tok_cache_write": tok["cache_w"]}
    return session, turns, tool_calls


def collect(cfg):
    """Walk the configured project folders and process every included transcript."""
    sessions, user_turns, tool_calls = [], [], []
    for d in glob.glob(cfg["project_glob"]):
        if not os.path.isdir(d): continue
        for f in glob.glob(os.path.join(d, "*.jsonl")):
            sid = os.path.basename(f)[:8]
            if sid in cfg["exclude"]: continue
            label = folder_label(d)
            with open(f, "r", encoding="utf-8", errors="replace") as fh:
                session, turns, tcs = process_transcript(fh, sid, label)
            sessions.append(session); user_turns.extend(turns); tool_calls.extend(tcs)
    sessions.sort(key=lambda s: s["start"] or "")
    return sessions, user_turns, tool_calls


def write_outputs(out, sessions, user_turns, tool_calls):
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "sessions.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sessions[0].keys())); w.writeheader(); w.writerows(sessions)
    with open(os.path.join(out, "user_turns.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["session", "label", "ts", "turn", "chars", "preview"])
        for t in user_turns:
            w.writerow([t["session"], t["label"], t["ts"], t["turn"], t["chars"], t["text"][:160].replace("\n", " ")])
    with open(os.path.join(out, "user_turns.jsonl"), "w", encoding="utf-8") as fh:
        for t in user_turns: fh.write(json.dumps(t, ensure_ascii=False) + "\n")
    with open(os.path.join(out, "tool_calls.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["session", "label", "ts", "tool", "target", "model"])
        w.writerows(tool_calls)


def print_headline(sessions, tool_calls, out):
    tot_turns = sum(s["user_turns"] for s in sessions)
    tot_tools = sum(s["tool_calls"] for s in sessions)
    tot_active = sum(s["active_min"] for s in sessions)
    tok_in = sum(s["tok_in"] for s in sessions); tok_out = sum(s["tok_out"] for s in sessions)
    tok_cr = sum(s["tok_cache_read"] for s in sessions)
    tool_mix = {}
    for tc in tool_calls: tool_mix[tc[3]] = tool_mix.get(tc[3], 0) + 1
    print(f"Included sessions: {len(sessions)}")
    print(f"Date span: {sessions[0]['start'][:10]} -> {sessions[-1]['start'][:10]}")
    print(f"User turns: {tot_turns:,}   Tool calls: {tot_tools:,}")
    print(f"Active dev time (gaps<=10m): {tot_active/60:,.1f} h")
    print(f"Tokens  in:{tok_in:,}  out:{tok_out:,}  cache_read:{tok_cr:,}")
    mods = {}
    for s in sessions:
        for k, v in json.loads(s["models"]).items(): mods[k] = mods.get(k, 0) + v
    print("Models (assistant msgs):", json.dumps(mods))
    print("Top tools:", ", ".join(f"{k}={v}" for k, v in sorted(tool_mix.items(), key=lambda x: -x[1])[:10]))
    print(f"Wrote CSVs to {out}")


def main():
    cfg = get_config()
    sessions, user_turns, tool_calls = collect(cfg)
    write_outputs(cfg["out"], sessions, user_turns, tool_calls)
    print_headline(sessions, tool_calls, cfg["out"])


if __name__ == "__main__":
    main()
