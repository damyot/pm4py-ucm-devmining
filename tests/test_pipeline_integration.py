# -*- coding: utf-8 -*-
"""End-to-end integration tests exercising the full extraction drivers.

The sessions driver is run against a synthetic Claude Code transcript store; the
git driver is run against a real throwaway git repository built in a tmp dir.
Together with the unit tests these cover the file-walking, CSV-writing and
subprocess wiring that the pure-function tests intentionally skip.
"""
import os
import csv
import json
import shutil
import subprocess

import pytest

import extract_claude_sessions as ecs
import extract_git as eg


# --------------------------------------------------------------------------- #
# sessions driver: collect + write_outputs + main
# --------------------------------------------------------------------------- #
def _write_transcript(path, records):
    with open(path, "w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r) + "\n")


def _make_projects_store(root):
    """Build a synthetic ~/.claude/projects layout: one main folder (2 sessions,
    one of which is excluded) plus one worktree folder (1 session)."""
    main = os.path.join(root, "C--Users-me-Claude-pm4py-ucm")
    wt = os.path.join(root, "C--Users-me-Claude-pm4py-ucm--claude-worktrees-epic-shaw-1")
    other = os.path.join(root, "C--Users-me-Claude-unrelated")  # must be ignored
    for d in (main, wt, other):
        os.makedirs(d)

    # main / included session: 1 turn, 1 tool call
    _write_transcript(os.path.join(main, "11111111aaaa.jsonl"), [
        {"timestamp": "2026-01-01T00:00:00Z", "message": {
            "role": "assistant", "model": "claude-opus-4-8-20260101",
            "usage": {"input_tokens": 10, "output_tokens": 5},
            "content": [{"type": "tool_use", "name": "Read", "input": {"file_path": "a.py"}}]}},
        {"timestamp": "2026-01-01T00:01:00Z",
         "message": {"role": "user", "content": "do the thing"}},
    ])
    # main / EXCLUDED session
    _write_transcript(os.path.join(main, "22222222bbbb.jsonl"), [
        {"timestamp": "2026-01-01T00:00:00Z",
         "message": {"role": "user", "content": "should be excluded"}},
    ])
    # worktree / included session: 2 turns, 0 tools
    _write_transcript(os.path.join(wt, "33333333cccc.jsonl"), [
        {"timestamp": "2026-01-02T00:00:00Z",
         "message": {"role": "user", "content": "first"}},
        {"timestamp": "2026-01-02T00:02:00Z",
         "message": {"role": "user", "content": "second"}},
    ])
    # unrelated project (no keyword match) session -> must not be picked up
    _write_transcript(os.path.join(other, "44444444dddd.jsonl"), [
        {"timestamp": "2026-01-03T00:00:00Z",
         "message": {"role": "user", "content": "unrelated"}},
    ])
    return root


def _cfg_for(store, out):
    return {
        "projects": store,
        "keyword": "pm4py-ucm",
        "project_glob": os.path.join(store, "*pm4py-ucm*"),
        "exclude": {"22222222"},
        "out": str(out),
    }


def test_collect_walks_folders_and_excludes(tmp_path):
    store = _make_projects_store(str(tmp_path / "projects"))
    cfg = _cfg_for(store, tmp_path / "out")
    sessions, turns, tool_calls = ecs.collect(cfg)

    # 2 included sessions (excluded + unrelated dropped), sorted by start time
    assert [s["session"] for s in sessions] == ["11111111", "33333333"]
    assert [s["label"] for s in sessions] == ["main", "wt:epic-shaw-1"]
    # 3 substantive turns total (1 + 2), 1 tool call
    assert sum(s["user_turns"] for s in sessions) == 3
    assert sum(s["tool_calls"] for s in sessions) == 1
    assert len(turns) == 3 and len(tool_calls) == 1


def test_write_outputs_roundtrip(tmp_path):
    store = _make_projects_store(str(tmp_path / "projects"))
    cfg = _cfg_for(store, tmp_path / "out")
    sessions, turns, tool_calls = ecs.collect(cfg)
    ecs.write_outputs(cfg["out"], sessions, turns, tool_calls)

    out = cfg["out"]
    for name in ("sessions.csv", "user_turns.csv", "user_turns.jsonl", "tool_calls.csv"):
        assert os.path.exists(os.path.join(out, name))

    with open(os.path.join(out, "sessions.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 2
    assert {r["session"] for r in rows} == {"11111111", "33333333"}

    with open(os.path.join(out, "tool_calls.csv"), encoding="utf-8") as fh:
        tc = list(csv.DictReader(fh))
    assert len(tc) == 1 and tc[0]["tool"] == "Read" and tc[0]["target"] == "a.py"


def test_sessions_main_and_headline(tmp_path, monkeypatch, capsys):
    store = _make_projects_store(str(tmp_path / "projects"))
    cfg = _cfg_for(store, tmp_path / "out")
    monkeypatch.setattr(ecs, "get_config", lambda: cfg)
    ecs.main()
    printed = capsys.readouterr().out
    assert "Included sessions: 2" in printed
    assert "User turns: 3" in printed
    assert "Tool calls: 1" in printed


# --------------------------------------------------------------------------- #
# git driver: run against a real throwaway repo
# --------------------------------------------------------------------------- #
def _run(repo, *args):
    subprocess.run(["git", "-C", repo, *args], check=True,
                   capture_output=True, text=True)


def _commit(repo, message, files):
    for rel, content in files.items():
        full = os.path.join(repo, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True) if os.path.dirname(rel) else None
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(content)
    _run(repo, "add", "-A")
    env = dict(os.environ,
               GIT_AUTHOR_NAME="Tester", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="Tester", GIT_COMMITTER_EMAIL="t@example.com")
    subprocess.run(["git", "-C", repo, "commit", "-m", message],
                   check=True, capture_output=True, text=True, env=env)


@pytest.fixture
def git_repo(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("git not available")
    repo = str(tmp_path / "repo")
    os.makedirs(repo)
    _run(repo, "init")
    _run(repo, "config", "user.name", "Tester")
    _run(repo, "config", "user.email", "t@example.com")
    _commit(repo, "feat: initial", {"src/app.py": "print(1)\n"})
    _run(repo, "tag", "v0.1.0")
    _commit(repo, "test: add tests", {"tests/test_app.py": "def test_x():\n    assert True\n"})
    _commit(repo, "fix: patch bug", {"src/app.py": "print(2)\n"})
    _run(repo, "tag", "v0.2.0")
    _commit(repo, "just a note", {"NOTES.md": "hello\n"})   # -> 'other'
    return repo


def test_git_main_end_to_end(tmp_path, monkeypatch, capsys, git_repo):
    cfg = {"repo": git_repo, "out": str(tmp_path / "out"), "results": str(tmp_path / "results")}
    monkeypatch.setattr(eg, "get_config", lambda: cfg)
    eg.main()

    printed = capsys.readouterr().out
    assert "Commits: 4" in printed
    assert "Releases: 2" in printed

    with open(os.path.join(cfg["out"], "commits.csv"), encoding="utf-8") as fh:
        commits = list(csv.DictReader(fh))
    types = [c["type"] for c in commits]
    assert types == ["feat", "test", "fix", "other"]   # chronological

    with open(os.path.join(cfg["results"], "commit_summary.csv"), encoding="utf-8") as fh:
        summary = {r["type"]: r for r in csv.DictReader(fh)}
    assert set(summary) == {"feat", "test", "fix", "other"}
    # the 'test' commit's insertions must be attributed to test churn
    assert int(summary["test"]["test_insertions"]) > 0

    with open(os.path.join(cfg["out"], "tests_over_time.csv"), encoding="utf-8") as fh:
        tot = {r["tag"]: r for r in csv.DictReader(fh)}
    assert tot["v0.1.0"]["test_files"] == "0"     # tests added after v0.1.0
    assert int(tot["v0.2.0"]["test_files"]) >= 1   # tests present by v0.2.0
