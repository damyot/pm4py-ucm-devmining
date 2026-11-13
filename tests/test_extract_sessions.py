# -*- coding: utf-8 -*-
"""Unit + integration tests for extract_claude_sessions.py.

These lock down the parsing rules behind the study's headline transcript numbers
(sessions / substantive user turns / tool calls). They run on synthetic
transcripts only -- no access to real Claude Code data is required.
"""
import json
import datetime
import pytest

import extract_claude_sessions as ecs


# --------------------------------------------------------------------------- #
# folder_label
# --------------------------------------------------------------------------- #
def test_folder_label_main():
    assert ecs.folder_label("/x/C--Users-me-Claude-pm4py-ucm") == "main"


def test_folder_label_worktree():
    d = "/x/C--Users-me-Claude-pm4py-ucm--claude-worktrees-epic-shaw-452b76"
    assert ecs.folder_label(d) == "wt:epic-shaw-452b76"


# --------------------------------------------------------------------------- #
# blocks_text
# --------------------------------------------------------------------------- #
def test_blocks_text_plain_string():
    text, tools, tool_only, real = ecs.blocks_text("hello world")
    assert text == "hello world" and tools == [] and tool_only is False and real is True


def test_blocks_text_blank_string_not_real():
    text, tools, tool_only, real = ecs.blocks_text("   ")
    assert text == "   " and real is False


def test_blocks_text_tool_use_extracted():
    content = [{"type": "text", "text": "run it"},
               {"type": "tool_use", "name": "Read", "input": {"file_path": "a.py"}}]
    text, tools, tool_only, real = ecs.blocks_text(content)
    assert text == "run it"
    assert tools == [{"name": "Read", "input": {"file_path": "a.py"}}]
    assert tool_only is False and real is True


def test_blocks_text_tool_result_only():
    content = [{"type": "tool_result", "content": "output"}]
    text, tools, tool_only, real = ecs.blocks_text(content)
    assert text == "" and tools == [] and tool_only is True and real is False


def test_blocks_text_tool_result_with_text_is_not_tool_only():
    content = [{"type": "tool_result", "content": "out"},
               {"type": "text", "text": "and here is my reply"}]
    text, tools, tool_only, real = ecs.blocks_text(content)
    assert tool_only is False and real is True and "reply" in text


def test_blocks_text_bare_string_in_list():
    text, tools, tool_only, real = ecs.blocks_text(["raw fragment"])
    assert text == "raw fragment" and real is True


# --------------------------------------------------------------------------- #
# is_substantive_turn -- the exact rule producing the "374 turns" count
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("text,tool_only,real,expected", [
    ("Please add a feature", False, True, True),   # normal user message
    ("", True, False, False),                       # tool-result-only message
    ("<system-reminder>x</system-reminder>", False, True, False),  # harness control msg
    ("", False, False, False),                      # empty
    ("real text", True, True, False),               # tool_only wins -> excluded
    ("text but not real", False, False, False),     # real flag false -> excluded
])
def test_is_substantive_turn(text, tool_only, real, expected):
    assert ecs.is_substantive_turn(text, tool_only, real) is expected


# --------------------------------------------------------------------------- #
# tool_target
# --------------------------------------------------------------------------- #
def test_tool_target_prefers_file_path():
    assert ecs.tool_target("Read", {"file_path": "a.py", "command": "x"}) == "a.py"


def test_tool_target_command_newlines_flattened():
    assert ecs.tool_target("Bash", {"command": "ls\n-la"}) == "ls -la"


def test_tool_target_truncates_to_90():
    long = "x" * 200
    assert ecs.tool_target("Bash", {"command": long}) == "x" * 90


def test_tool_target_non_dict_and_no_match():
    assert ecs.tool_target("X", "notadict") == ""
    assert ecs.tool_target("X", {"unrelated": "v"}) == ""


# --------------------------------------------------------------------------- #
# parse_ts
# --------------------------------------------------------------------------- #
def test_parse_ts_variants():
    assert ecs.parse_ts("2026-01-01T00:00:00Z") == \
        datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)
    assert ecs.parse_ts("") is None
    assert ecs.parse_ts(None) is None
    assert ecs.parse_ts("not-a-date") is None


# --------------------------------------------------------------------------- #
# active_minutes -- the IDLE_GAP rule behind "active dev time"
# --------------------------------------------------------------------------- #
def test_active_minutes_excludes_idle_gaps():
    base = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)
    ts = [base,
          base + datetime.timedelta(seconds=300),    # +5m  -> counted (<=600)
          base + datetime.timedelta(seconds=300 + 1200)]  # +20m -> idle (>600)
    assert ecs.active_minutes(ts) == pytest.approx(5.0)


def test_active_minutes_empty():
    assert ecs.active_minutes([]) == 0.0


# --------------------------------------------------------------------------- #
# normalize_models
# --------------------------------------------------------------------------- #
def test_normalize_models():
    raw = {"claude-opus-4-8-20260101": 3, "claude-fable-5-20251201": 2, "<synthetic>": 1}
    assert ecs.normalize_models(raw) == {"opus-4-8": 3, "fable-5": 2, "<synthetic>": 1}


# --------------------------------------------------------------------------- #
# process_transcript -- full integration over a synthetic transcript
# --------------------------------------------------------------------------- #
def _line(obj):
    return json.dumps(obj)


def _synthetic_transcript():
    t0 = "2026-01-01T00:00:00Z"
    t1 = "2026-01-01T00:05:00Z"          # +300s from t0  -> active
    t2 = "2026-01-01T00:25:00Z"          # +1200s from t1 -> idle
    return [
        # assistant message: 2 tool calls + usage + model
        _line({"timestamp": t0, "message": {
            "role": "assistant",
            "model": "claude-opus-4-8-20260101",
            "usage": {"input_tokens": 100, "output_tokens": 40,
                      "cache_read_input_tokens": 7, "cache_creation_input_tokens": 3},
            "content": [
                {"type": "text", "text": "on it"},
                {"type": "tool_use", "name": "Read", "input": {"file_path": "a.py"}},
                {"type": "tool_use", "name": "Grep", "input": {"pattern": "foo"}},
            ]}}),
        # substantive user turn
        _line({"timestamp": t1, "message": {"role": "user", "content": "Please add a feature"}}),
        # tool-result-only user message -> NOT a turn
        _line({"timestamp": t2, "message": {"role": "user",
               "content": [{"type": "tool_result", "content": "ok"}]}}),
        # harness/system control message (leading '<') -> NOT a turn (no timestamp)
        _line({"message": {"role": "user", "content": "<system-reminder>hi</system-reminder>"}}),
        # malformed json -> skipped
        "{ this is not json",
        # blank line -> skipped
        "",
        # record with no message dict -> skipped
        _line({"timestamp": "2026-01-01T00:00:10Z", "foo": 1}),
    ]


def test_process_transcript_counts():
    session, turns, tool_calls = ecs.process_transcript(_synthetic_transcript(), "abcd1234", "main")
    assert session["user_turns"] == 1
    assert session["assistant_msgs"] == 1
    assert session["tool_calls"] == 2
    assert json.loads(session["tools"]) == {"Read": 1, "Grep": 1}
    assert json.loads(session["models"]) == {"opus-4-8": 1}


def test_process_transcript_tokens():
    session, _, _ = ecs.process_transcript(_synthetic_transcript(), "abcd1234", "main")
    assert (session["tok_in"], session["tok_out"],
            session["tok_cache_read"], session["tok_cache_write"]) == (100, 40, 7, 3)


def test_process_transcript_turn_payload():
    _, turns, _ = ecs.process_transcript(_synthetic_transcript(), "abcd1234", "main")
    assert len(turns) == 1
    t = turns[0]
    assert t["session"] == "abcd1234" and t["label"] == "main" and t["turn"] == 1
    assert t["text"] == "Please add a feature" and t["chars"] == len("Please add a feature")


def test_process_transcript_tool_call_rows():
    _, _, tool_calls = ecs.process_transcript(_synthetic_transcript(), "abcd1234", "main")
    # row = [session, label, ts, tool, target, model]
    assert [tc[3] for tc in tool_calls] == ["Read", "Grep"]
    assert tool_calls[0][4] == "a.py" and tool_calls[1][4] == "foo"
    assert all(tc[0] == "abcd1234" and tc[1] == "main" for tc in tool_calls)


def test_process_transcript_tool_calls_carry_short_model():
    """The emitting assistant's model travels with each tool call, so the event
    log can compare agent generations."""
    _, _, tool_calls = ecs.process_transcript(_synthetic_transcript(), "abcd1234", "main")
    assert all(len(tc) == 6 for tc in tool_calls)
    assert [tc[5] for tc in tool_calls] == ["opus-4-8", "opus-4-8"]


@pytest.mark.parametrize("full,short", [
    ("claude-opus-4-8-20260101", "opus-4-8"),
    ("claude-fable-5-20251201", "fable-5"),
    ("claude-fable-5-2", "fable-5-2"),            # a minor version is not a date
    ("claude-fable-5-2-20261101", "fable-5-2"),
    ("claude-opus-4-7", "opus-4-7"),
    ("<synthetic>", "<synthetic>"),
    (None, ""),
    ("", ""),
])
def test_short_model(full, short):
    assert ecs.short_model(full) == short


def test_process_transcript_timing():
    session, _, _ = ecs.process_transcript(_synthetic_transcript(), "abcd1234", "main")
    assert session["start"].startswith("2026-01-01T00:00:00")
    assert session["end"].startswith("2026-01-01T00:25:00")
    assert session["wall_min"] == pytest.approx(25.0)
    assert session["active_min"] == pytest.approx(5.0)


def test_process_transcript_empty():
    session, turns, tool_calls = ecs.process_transcript([], "zzzz0000", "main")
    assert turns == [] and tool_calls == []
    assert session["user_turns"] == 0 and session["tool_calls"] == 0
    assert session["start"] == "" and session["end"] == "" and session["wall_min"] == 0
    assert json.loads(session["tools"]) == {}


# --------------------------------------------------------------------------- #
# get_config -- env-var overrides
# --------------------------------------------------------------------------- #
def test_get_config_defaults():
    cfg = ecs.get_config(env={})
    assert cfg["keyword"] == "pm4py-ucm"
    assert cfg["exclude"] == {"c2155e3c", "708b2198", "0445ab88"}
    assert cfg["project_glob"].endswith("*pm4py-ucm*")


def test_get_config_overrides():
    cfg = ecs.get_config(env={"PROJECT_KEYWORD": "myproj",
                              "EXCLUDE_SESSIONS": "aa,bb",
                              "CLAUDE_PROJECTS_DIR": "/data/proj"})
    assert cfg["keyword"] == "myproj"
    assert cfg["exclude"] == {"aa", "bb"}
    assert cfg["project_glob"] == "/data/proj/*myproj*" or cfg["project_glob"].endswith("*myproj*")
