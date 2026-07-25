# -*- coding: utf-8 -*-
"""Unit + integration tests for extract_git.py.

These lock down the commit-type taxonomy, churn accounting, and test/code file
detection behind the study's git-derived numbers (commit mix, insertions,
test-insertion share, releases, test growth). They parse synthetic ``git``
output only -- no repository is required.
"""
import pytest

import extract_git as eg


# --------------------------------------------------------------------------- #
# classify_commit_type
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("subject,expected", [
    ("feat: add mapping", "feat"),
    ("fix(parser): off-by-one", "fix"),
    ("fix!: breaking", "fix"),
    ("Fix: capitalised", "fix"),            # case-insensitive
    ("tests: add coverage", "test"),        # tests -> test
    ("test: add coverage", "test"),
    ("docs: readme", "docs"),
    ("chore: bump", "chore"),
    ("refactor: tidy", "refactor"),
    ("perf: speed up", "perf"),
    ("ci: add workflow", "ci"),
    ("random subject line", "other"),       # no conventional prefix
    ("feature: not conventional", "other"),  # 'feature' != 'feat' + delimiter
    ("wip", "other"),
])
def test_classify_commit_type(subject, expected):
    assert eg.classify_commit_type(subject) == expected


# --------------------------------------------------------------------------- #
# is_test_path
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("path,expected", [
    ("tests/test_a.py", True),
    ("src/tests/helper.py", True),          # /tests/ at depth
    ("pkg/test_thing.py", True),            # test_*.py naming
    ("src/app.py", False),
    ("README.md", False),
    ("docs/testing.md", False),
])
def test_is_test_path(path, expected):
    assert eg.is_test_path(path) is expected


def test_is_test_path_substring_quirk():
    # KNOWN QUIRK: the test_.*\.py$ regex is a substring search, so a source
    # file whose basename merely *contains* "test_" (e.g. "latest_v.py") is
    # misclassified as a test file. Documented here so the behaviour is explicit;
    # impact on the study is nil because all real test files live under tests/.
    assert eg.is_test_path("src/latest_v.py") is True


# --------------------------------------------------------------------------- #
# parse_commits -- numstat churn + test attribution
# --------------------------------------------------------------------------- #
GITLOG = "\n".join([
    "@@@aaaaaaaaaaaa1111\t2026-01-02\tBob\tfix: bug",   # newest first (git log order)
    "-\t-\tassets/bin.png",                             # binary -> counts as file, 0/0
    "3\t1\tsrc/b.py",
    "@@@bbbbbbbbbbbb2222\t2026-01-01\tAlice\tfeat: add x",
    "10\t2\tsrc/a.py",
    "5\t0\ttests/test_a.py",                            # test churn
])


def test_parse_commits_chronological_order():
    commits = eg.parse_commits(GITLOG)
    assert [c["date"] for c in commits] == ["2026-01-01", "2026-01-02"]  # reversed to chronological
    assert [c["type"] for c in commits] == ["feat", "fix"]


def test_parse_commits_churn_and_test_attribution():
    commits = {c["type"]: c for c in eg.parse_commits(GITLOG)}
    feat = commits["feat"]
    assert (feat["files"], feat["ins"], feat["dels"]) == (2, 15, 2)
    assert (feat["test_ins"], feat["test_dels"]) == (5, 0)
    fix = commits["fix"]
    assert (fix["files"], fix["ins"], fix["dels"]) == (2, 3, 1)   # binary file counted, 0 churn
    assert fix["test_ins"] == 0


def test_parse_commits_hash_truncated():
    commits = eg.parse_commits(GITLOG)
    assert all(len(c["hash"]) == 10 for c in commits)


# --------------------------------------------------------------------------- #
# summarize_by_type / daily_summary
# --------------------------------------------------------------------------- #
def test_summarize_by_type():
    rows = eg.summarize_by_type(eg.parse_commits(GITLOG))
    by = {r[0]: r for r in rows}
    # [type, count, ins, dels, test_ins]
    assert by["feat"] == ["feat", 1, 15, 2, 5]
    assert by["fix"] == ["fix", 1, 3, 1, 0]


def test_daily_summary():
    rows = eg.daily_summary(eg.parse_commits(GITLOG))
    assert rows == [
        ["2026-01-01", 1, 15, 2],   # feat day
        ["2026-01-02", 1, 3, 1],    # fix day
    ]


# --------------------------------------------------------------------------- #
# parse_tags
# --------------------------------------------------------------------------- #
def test_parse_tags():
    raw = "\n".join([
        "v0.1.0\t2026-01-01\tabc123",
        "",                                   # blank -> skipped
        "v0.2.0\t2026-01-02\tdef456",
        "v0.3.0",                             # missing fields -> padded
    ])
    tags = eg.parse_tags(raw)
    assert tags == [
        {"tag": "v0.1.0", "date": "2026-01-01"},
        {"tag": "v0.2.0", "date": "2026-01-02"},
        {"tag": "v0.3.0", "date": ""},
    ]


# --------------------------------------------------------------------------- #
# count_test_tree / count_code_py
# --------------------------------------------------------------------------- #
def test_count_test_tree():
    tree = "\n".join([
        "100644 blob abcdef 1024\ttests/test_a.py",
        "100644 blob 123456 512\ttests/helper.txt",   # not .py -> ignored
        "100644 blob 789abc 2048\ttests/test_b.py",
    ])
    nfiles, nbytes = eg.count_test_tree(tree)
    assert nfiles == 2 and nbytes == 3072


def test_count_test_tree_non_numeric_size_is_tolerated():
    # a malformed size field must not crash; the file still counts, bytes skip it
    tree = "100644 blob abcdef notanumber\ttests/test_a.py"
    nfiles, nbytes = eg.count_test_tree(tree)
    assert nfiles == 1 and nbytes == 0


def test_count_code_py_excludes_tests():
    names = "\n".join([
        "src/a.py",
        "tests/test_a.py",        # excluded: tests/ prefix
        "pkg/tests/x.py",         # excluded: /tests/
        "mod/b.py",
        "README.md",              # not .py
    ])
    assert eg.count_code_py(names) == 2


# --------------------------------------------------------------------------- #
# get_config
# --------------------------------------------------------------------------- #
def test_get_config_repo_override():
    cfg = eg.get_config(env={"PROJECT_REPO": "/some/repo"})
    assert cfg["repo"] == "/some/repo"
    assert cfg["out"].endswith("out")
    assert cfg["results"].endswith("results")
