# -*- coding: utf-8 -*-
"""Unit + integration tests for make_event_log.py.

These pin down the activity abstraction, the artifact classification, the
temporal join of tool calls onto their originating turn, and -- importantly --
that no raw tool target (path or shell command) can leak into the published log.
"""
import pytest

import make_event_log as mel


# --------------------------------------------------------------------------- #
# shell_kind
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("cmd,expected", [
    ("python -m pytest tests/test_a.py -q", "TEST"),
    ("pytest", "TEST"),
    ("git status --short", "VCS"),
    ("git log --oneline -8 && echo done", "VCS"),
    ("python -m py_compile web/app.py", "SHELL"),   # compiling is not testing
    ("ls web/", "SHELL"),
    ("", "SHELL"),
    (None, "SHELL"),
])
def test_shell_kind(cmd, expected):
    assert mel.shell_kind(cmd) == expected


def test_shell_kind_test_wins_over_vcs():
    # a command doing both is classified by the more informative activity
    assert mel.shell_kind("git stash && pytest -q") == "TEST"


# --------------------------------------------------------------------------- #
# coarse_activity
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("tool,target,expected", [
    ("Read", "a.py", "EXPLORE"),
    ("Grep", "foo", "EXPLORE"),
    ("Glob", "**/*.py", "EXPLORE"),
    ("Edit", "a.py", "EDIT"),
    ("Write", "b.py", "EDIT"),
    ("NotebookEdit", "n.ipynb", "EDIT"),
    ("TaskUpdate", "", "PLAN"),
    ("TodoWrite", "", "PLAN"),
    ("AskUserQuestion", "", "ASK"),
    ("Agent", "", "DELEGATE"),
    ("mcp__Claude_Browser__computer", "", "BROWSE"),
    ("mcp__claude-in-chrome__navigate", "", "BROWSE"),
    ("mcp__ccd_session__mark_chapter", "", "PLAN"),
    ("SendUserFile", "", "OTHER"),
    ("TotallyUnknownTool", "", "OTHER"),
])
def test_coarse_activity(tool, target, expected):
    assert mel.coarse_activity(tool, target) == expected


@pytest.mark.parametrize("tool", ["Bash", "PowerShell"])
def test_coarse_activity_splits_shell_by_command(tool):
    # shell tools are ~a quarter of all events; splitting them keeps the
    # edit -> test -> fix loop visible
    assert mel.coarse_activity(tool, "python -m pytest -q") == "TEST"
    assert mel.coarse_activity(tool, "git commit -m x") == "VCS"
    assert mel.coarse_activity(tool, "ls -la") == "SHELL"


def test_coarse_activity_handles_missing_tool():
    assert mel.coarse_activity(None, "") == "OTHER"
    assert mel.coarse_activity("", "") == "OTHER"


# --------------------------------------------------------------------------- #
# artifact_type
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("target,expected", [
    ("tests/test_a.py", "test"),
    ("pm4py_ucm/tests/helper.py", "test"),
    (r"C:\repo\tests\test_x.py", "test"),        # backslashes normalised
    ("notebooks/demo.ipynb", "notebook"),
    ("README.md", "doc"),
    ("docs/guide.rst", "doc"),
    ("pyproject.toml", "config"),
    ("app.yml", "config"),
    ("web/index.html", "web"),
    ("results/devlog.csv", "data"),
    ("model.jucm", "data"),
    ("pm4py_ucm/api.py", "source"),
    ("", ""),
    (None, ""),
    ("git status", ""),                           # a command is not an artifact
])
def test_artifact_type(target, expected):
    assert mel.artifact_type(target) == expected


def test_artifact_type_prefers_test_over_source():
    # a .py under tests/ is a test, not source
    assert mel.artifact_type("tests/test_conversion.py") == "test"


# --------------------------------------------------------------------------- #
# temporal join
# --------------------------------------------------------------------------- #
TURNS = [
    {"gid": "1", "session": "s1", "ts": "2026-01-01T10:00:00.000Z", "week": "2026-W01",
     "primary": "feature", "flags": {"cc"}, "is_duplicate": False},
    {"gid": "2", "session": "s1", "ts": "2026-01-01T12:00:00.000Z", "week": "2026-W01",
     "primary": "fix", "flags": {"ca", "rw"}, "is_duplicate": False},
    {"gid": "3", "session": "s1", "ts": "2026-01-01T14:00:00.000Z", "week": "2026-W01",
     "primary": "fix", "flags": set(), "is_duplicate": True},   # replayed turn
]


def test_find_turn_picks_most_recent_preceding():
    st = mel.index_turns_by_session(TURNS)["s1"]
    assert mel.find_turn(st, "2026-01-01T11:00:00.000Z")["gid"] == "1"
    assert mel.find_turn(st, "2026-01-01T13:00:00.000Z")["gid"] == "2"
    assert mel.find_turn(st, "2026-01-01T23:00:00.000Z")["gid"] == "3"


def test_find_turn_boundary_is_inclusive():
    st = mel.index_turns_by_session(TURNS)["s1"]
    assert mel.find_turn(st, "2026-01-01T12:00:00.000Z")["gid"] == "2"


def test_find_turn_before_first_returns_none():
    st = mel.index_turns_by_session(TURNS)["s1"]
    assert mel.find_turn(st, "2026-01-01T09:00:00.000Z") is None


def test_index_turns_by_session_sorts():
    shuffled = [TURNS[2], TURNS[0], TURNS[1]]
    assert [t["gid"] for t in mel.index_turns_by_session(shuffled)["s1"]] == ["1", "2", "3"]


# --------------------------------------------------------------------------- #
# build_events
# --------------------------------------------------------------------------- #
TOOL_CALLS = [
    {"session": "s1", "label": "main", "ts": "2026-01-01T09:30:00.000Z",
     "tool": "Read", "target": "a.py", "model": "opus-4-8"},          # before turn 1
    {"session": "s1", "label": "main", "ts": "2026-01-01T10:30:00.000Z",
     "tool": "Edit", "target": "pm4py_ucm/api.py", "model": "opus-4-8"},
    {"session": "s1", "label": "main", "ts": "2026-01-01T10:31:00.000Z",
     "tool": "PowerShell", "target": "python -m pytest -q", "model": "opus-4-8"},
    {"session": "s1", "label": "main", "ts": "2026-01-01T12:30:00.000Z",
     "tool": "Grep", "target": "tests/test_a.py", "model": "fable-5"},
    {"session": "s1", "label": "main", "ts": "2026-01-01T14:30:00.000Z",
     "tool": "Edit", "target": "x.py", "model": "opus-4-8"},          # under replayed turn
]
TOPICS = {"1": "dashboards", "2": "visualization & layout"}


def _build():
    return mel.build_events(TOOL_CALLS, TURNS, TOPICS)


def test_build_events_drops_unattributed_and_duplicates():
    events, stats = _build()
    assert stats["unattributed"] == 1        # the 09:30 call precedes turn 1
    assert stats["dropped_duplicate"] == 1   # the 14:30 call belongs to a replay
    assert len(events) == 3
    assert {"3"} not in [{e["case:concept:name"]} for e in events]


def test_build_events_assigns_correct_cases():
    events, _ = _build()
    assert [e["case:concept:name"] for e in events] == ["1", "1", "2"]
    assert [e["concept:name"] for e in events] == ["EDIT", "TEST", "EXPLORE"]


def test_build_events_keeps_raw_tool_alongside_coarse_activity():
    events, _ = _build()
    assert [e["tool"] for e in events] == ["Edit", "PowerShell", "Grep"]


def test_build_events_case_attributes():
    events, _ = _build()
    e = events[0]
    assert e["case:primary_intent"] == "feature"
    assert e["case:concern"] == "dashboards"
    assert e["case:session"] == "s1" and e["case:worktree"] == "main"
    assert e["case:cross_cutting"] == 1 and e["case:corrects_agent"] == 0


def test_build_events_flags_are_independent_booleans():
    events, _ = _build()
    fix = [e for e in events if e["case:concept:name"] == "2"][0]
    assert fix["case:corrects_agent"] == 1
    assert fix["case:rework"] == 1
    assert fix["case:cross_cutting"] == 0
    assert fix["case:user_incorrect"] == 0


def test_build_events_carries_agent_model_and_artifact_type():
    events, _ = _build()
    assert events[0]["agent_model"] == "opus-4-8"
    assert events[0]["artifact_type"] == "source"
    assert events[2]["agent_model"] == "fable-5"
    assert events[2]["artifact_type"] == "test"


def test_build_events_sorted_by_case_then_time():
    events, _ = _build()
    keys = [(e["case:concept:name"], e["time:timestamp"]) for e in events]
    assert keys == sorted(keys)


# --------------------------------------------------------------------------- #
# privacy -- the published log must never carry raw targets
# --------------------------------------------------------------------------- #
def test_no_raw_target_field_is_emitted():
    assert "target" not in mel.FIELDS


def test_no_event_value_contains_a_raw_path_or_command():
    events, _ = _build()
    leaky = ("pm4py_ucm/api.py", "python -m pytest -q", "tests/test_a.py", "a.py", "x.py")
    for e in events:
        for value in e.values():
            assert str(value) not in leaky, f"raw target leaked: {value}"


def test_event_rows_match_declared_fields_exactly():
    events, _ = _build()
    for e in events:
        assert set(e.keys()) == set(mel.FIELDS)


# --------------------------------------------------------------------------- #
# loading / writing
# --------------------------------------------------------------------------- #
def test_load_turns_splits_flags_and_duplicate_marker(tmp_path):
    p = tmp_path / "turns_labeled.csv"
    p.write_text(
        "gid,session,ts,week,primary,flags,is_duplicate\n"
        "1,s1,2026-01-01T10:00:00.000Z,2026-W01,feature,cc|ca,0\n"
        "2,s1,2026-01-01T11:00:00.000Z,2026-W01,fix,,1\n",
        encoding="utf-8")
    turns = mel.load_turns(str(p))
    assert turns[0]["flags"] == {"cc", "ca"} and turns[0]["is_duplicate"] is False
    assert turns[1]["flags"] == set() and turns[1]["is_duplicate"] is True


def test_load_topics(tmp_path):
    p = tmp_path / "turn_topic.csv"
    p.write_text("gid,topic\n1,dashboards\n3,mining & filtering\n", encoding="utf-8")
    assert mel.load_topics(str(p)) == {"1": "dashboards", "3": "mining & filtering"}


def test_write_csv_roundtrip(tmp_path):
    import csv
    events, _ = _build()
    p = tmp_path / "devlog.csv"
    mel.write_csv(events, str(p))
    with open(p, encoding="utf-8", newline="") as fh:
        back = list(csv.DictReader(fh))
    assert len(back) == len(events)
    assert list(back[0].keys()) == mel.FIELDS
    assert back[0]["case:concept:name"] == "1" and back[0]["concept:name"] == "EDIT"
