# -*- coding: utf-8 -*-
"""Tests for the Period-2 scripts: cutoff filtering, turn numbering and
de-duplication, label parsing, and the prompt-free labelled-turn rows that feed
the Period-2 statistics and event log."""
import json

import period2_extract as pe
import period2_results as pr
import period2_labels as pl


def _line(ts, sidechain=False):
    return json.dumps({"timestamp": ts, "isSidechain": sidechain, "message": {"role": "user", "content": "x"}})


def test_after_cutoff_keeps_only_later_main_thread_records():
    lines = [_line("2026-07-22T10:00:00.000Z"), _line("2026-07-23T00:52:14.000Z"),
             _line("2026-07-28T14:16:00.000Z"), _line("2026-07-29T09:00:00.000Z", sidechain=True),
             "not json", json.dumps({"type": "summary"})]
    kept = pe.after_cutoff(lines, "2026-07-23T00:52:14")
    assert [json.loads(l)["timestamp"] for l in kept] == ["2026-07-28T14:16:00.000Z"]


def test_number_turns_is_chronological_and_marks_replays():
    turns = [{"session": "b", "label": "main", "ts": "2026-08-02T00:00:00Z", "text": "second"},
             {"session": "a", "label": "main", "ts": "2026-08-01T00:00:00Z", "text": "first"},
             {"session": "b", "label": "main", "ts": "2026-08-01T00:00:00Z", "text": "first"},   # fork replay
             {"session": "a", "label": "main", "ts": "2026-08-03T00:00:00Z", "text": "old"}]     # seen in Period 1
    index = pe.number_turns(turns, known_texts={"old"}, first_gid=375)
    assert [r["gid"] for r in index] == [375, None, 376, None]
    assert [r["dup_of"] for r in index] == [None, 375, None, 0]
    assert all("text" not in r for r in index)            # the index is prompt-free
    assert pe.FIRST_GID == 375


def test_parse_labels():
    assert pr.parse_labels("375 fix|376 rel cc|\n377 feat ca rw") == {
        375: ("fix", []), 376: ("rel", ["cc"]), 377: ("feat", ["ca", "rw"])}


def test_iso_week():
    assert pr.iso_week("2026-07-28T14:16:00.000Z") == "2026-W31"
    assert pr.iso_week("2026-11-13T09:17:00.000Z") == "2026-W46"


def _index():
    return [{"session": "a", "label": "main", "ts": "2026-08-01T00:00:00Z", "gid": 375, "dup_of": None},
            {"session": "b", "label": "main", "ts": "2026-08-01T00:00:00Z", "gid": None, "dup_of": 375},
            {"session": "a", "label": "main", "ts": "2026-08-02T00:00:00Z", "gid": 376, "dup_of": None},
            {"session": "a", "label": "main", "ts": "2026-08-03T00:00:00Z", "gid": 377, "dup_of": None},
            {"session": "x", "label": "main", "ts": "2026-08-04T00:00:00Z", "gid": 378, "dup_of": None},
            {"session": "a", "label": "main", "ts": "2026-08-05T00:00:00Z", "gid": 379, "dup_of": None}]


def test_labelled_rows_excludes_sessions_and_flags_duplicates():
    labels = pr.parse_labels("375 fix ca|376 other|377 feat cc|379 rel")
    rows = pr.labelled_rows(_index(), labels, excluded={"x"}, drop={379: "near-duplicate"})
    assert [r["session"] for r in rows] == ["a", "b", "a", "a", "a"]        # session x is gone
    assert [r["is_duplicate"] for r in rows] == [0, 1, 0, 0, 1]
    assert rows[1]["primary"] == "fix" and rows[1]["flags"] == ""           # replay inherits intent only
    assert rows[0]["flags"] == "ca" and rows[0]["week"] == "2026-W31"
    assert set(rows[0]) == {"gid", "session", "ts", "week", "primary", "flags", "is_duplicate"}


def test_distributions_count_only_substantive_unique_turns():
    labels = pr.parse_labels("375 fix ca|376 other|377 feat cc|379 rel")
    rows = pr.labelled_rows(_index(), labels, excluded={"x"}, drop={379: "near-duplicate"})
    n, intent, flags = pr.distributions(rows)
    assert n == 2 and dict(intent) == {"fix": 1, "feature": 1}
    assert dict(flags) == {"ca": 1, "cc": 1}


def test_shipped_labels_are_well_formed():
    labels = pr.parse_labels(pl.L)
    assert min(labels) == pe.FIRST_GID
    assert all(p in pr.NAME for p, _ in labels.values())
    assert all(f in pr.FLAG_NAME for _, fl in labels.values() for f in fl)
    assert not set(pl.DROP) & set(labels)                 # a dropped turn carries no label
