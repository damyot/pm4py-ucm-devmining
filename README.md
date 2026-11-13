# pm4py-ucm-devmining

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.21611544.svg)](https://doi.org/10.5281/zenodo.21611544)

Reproducible **reflexive analysis of AI-assisted software development**: it mines
the Claude Code session transcripts and the git history of the
[PM4Py-UCM](https://github.com/ProcessMining-uOttawa/pm4py-ucm) project to quantify
*how* the tool was built with an AI coding agent — the workflow, the interaction
mix (features, fixes, corrections, cross-cutting consistency work), effort over
time, and how the test suite grew alongside features.

![From an AI agent's build logs to trustworthy evidence — inputs, the reflexive-mining pipeline, and its outputs](diagrams/pipeline_compact.png)

> **Privacy.** This repository never contains raw prompts, chat transcripts, or
> any turn text. Only prompt-free, aggregated metrics are tracked (see
> `results/`). Text-bearing derivatives live under `out/` and are git-ignored.

## Pipeline

| Stage | Script | Input | Output (tracked?) |
|-------|--------|-------|-------------------|
| 1. Sessions | `extract_claude_sessions.py` | `~/.claude/projects/*pm4py-ucm*/*.jsonl` | `out/sessions.csv`, `out/user_turns.*`, `out/tool_calls.csv` (git-ignored) |
| 2. Git | `extract_git.py` | the `pm4py-ucm` repo | `out/commits.csv`, `out/tags.csv`, `out/tests_over_time.csv` (git-ignored) |
| 3. Review file | `make_review.py` | `out/user_turns.jsonl` | `out/turns_for_review.txt` (git-ignored) |
| 4a. Auto classify | `classify_turns.py` | user turns | rule-based first pass |
| 4b. LLM classify | `classify_turns_llm.py` | user turns (+ context) | needs `ANTHROPIC_API_KEY` |
| 4c. Expert labels | `manual_labels.py` | 374 hand/LLM labels | **`results/*.csv` (tracked, prompt-free)** |
| 5. Sanitise | `sanitize.py` | any text file | paths/usernames scrubbed, for optional sharing |
| 6. Event log | `make_event_log.py` | `out/tool_calls.csv` + `results/turns_labeled.csv` + `results/turn_topic.csv` | **`results/devlog.csv` + `devlog.xes` (tracked, prompt-free)** |

## Corpus & inclusion (frozen for reproducibility)

- **Sessions:** all Claude Code transcripts in project folders matching `*pm4py-ucm*`,
  **excluding** ids `c2155e3c` (a different project, SymboleoAC), `708b2198`
  (unrelated spike), `0445ab88` (a 3-minute compacted resume stub). → **18 sessions**.
- **Git cutoff:** commits through **2026-07-22** (release `v0.7.4`).
- **Turn de-duplication:** exact-duplicate turn texts created by session *resumes*
  are collapsed to their earliest occurrence (48 removed); interrupts and
  image/skill-injected turns are excluded from intent statistics.

## Interaction taxonomy

**Primary intent (one per turn):** feature · fix · refactor · test_qa · design ·
docs · release_ops · data_analysis · clarification · meta_process.

**Cross-cutting flags (zero+):**
- `cross_cutting` — propagate a change across auxiliary artefacts for consistency
  (README, test counts/classification, notebooks, project save/load schema, exporters, diagrams)
- `corrects_agent` — correcting an agent mistake / hallucination / regression
- `user_incorrect` — the user's own request/assumption was shown wrong or retracted
- `rework` — revisiting work previously considered done
- `scope_change` — changing an earlier requirement

## Reproduce

```bash
python extract_claude_sessions.py    # -> out/
python extract_git.py                # -> out/
python make_review.py                # -> out/turns_for_review.txt
python manual_labels.py              # -> results/  (prompt-free)
# optional automated pass (needs API key):  python classify_turns_llm.py
```

## Tests

The two extraction scripts — which produce the study's headline numbers (sessions,
substantive user turns, tool calls, and the git-derived commit/test metrics) — are
covered by a `pytest` suite that pins down every parsing rule on synthetic inputs,
so the extractors can be trusted without access to the private transcripts:

```bash
pip install pytest pytest-cov
python -m pytest tests/ -q --cov=extract_claude_sessions --cov=extract_git --cov-report=term-missing
```

65 tests, **99% line coverage** of both extractors. Coverage includes the exact
turn-inclusion rule (real text, not a tool result, not a harness `<…>` control
message), tool-call counting and target extraction, token/model aggregation, the
≤10-min active-time rule, the conventional-commit taxonomy and churn/test-churn
attribution, and full end-to-end runs against a synthetic transcript store and a
throwaway git repository. The extraction modules are import-safe (no filesystem or
git access on import), which is what makes them testable in isolation.

## Mining the development record as a process

`make_event_log.py` turns the mined record into a standard event log that PM4Py
(or any process-mining tool, including PM4Py-UCM itself) can consume:

```bash
python make_event_log.py     # -> results/devlog.csv + results/devlog.xes
```

| Concept | Choice |
|---|---|
| **Case** | one user turn — the request handed to the agent |
| **Event** | one agent tool call executing that request |
| **Activity** | `concept:name` = coarse activity; `tool` keeps the original name |
| **Timestamp** | the tool call's time (millisecond precision) |

**285 cases · 8,739 events · 10 coarse activities · 42 raw tools.** The coarse
alphabet is `EXPLORE · EDIT · TEST · VCS · SHELL · BROWSE · PLAN · ASK ·
DELEGATE · OTHER`. Shell calls are split by what they *run* (pytest → `TEST`,
git → `VCS`), because `Bash`/`PowerShell` alone are a quarter of all events and
lumping them together would hide the edit→test→fix loop. Both granularities ship
in every row, so the abstraction level is an analysis-time choice.

The interaction taxonomy travels as **case attributes**
(`case:primary_intent`, `case:concern`, and one boolean per cross-cutting flag),
which is what makes the log interesting: you can mine and compare one process
model per intent (feature vs. fix) or per flag (`corrects_agent` true vs. false).
Event-level attributes add `artifact_type` (source/test/doc/config/web/data/
notebook) and `agent_model` (`opus-4-7`/`opus-4-8`/`fable-5`), the latter enabling
concept-drift analysis across agent generations.

**Inclusion.** The 48 duplicate turns created by session resumes are dropped,
together with the tool calls attributed to them (1,589 events, of which 1,246 are
byte-identical replays of calls that are retained in their original session).
Interrupt/attachment turns are kept but labelled: filtering `case:primary_intent`
to exclude `interrupt` and `other(image/skill)` reproduces the study's
substantive-turn set.

**Privacy.** Raw tool targets (absolute paths, shell commands) are never emitted —
only the derived `artifact_type`. The log is prompt-free and safe to publish; a
test asserts that no raw target can leak.

**Note on variants.** With 267 distinct variants over 285 cases, flat control-flow
discovery yields a spaghetti model, as expected for developer-behaviour logs. The
signal is in the directly-follows relations, the attribute-conditioned
comparisons, and the usual remedies (collapse consecutive repeats, filter to top
variants) — all of which PM4Py-UCM's filtering and activity-renaming support.

## Update: Period 2 (v0.7.5 → v0.9.1, November 2026)

The paper's corpus (**Period 1**, v0.2.0 → v0.7.4) is frozen: `results/` is not
rewritten, and it is what the paper and the Zenodo deposit describe. Development
continued, so the same method was applied to what came after the cutoff
(**Period 2**, 2026-07-28 → 2026-11-13, releases v0.7.5 → v0.9.1). Its
prompt-free results live in a separate folder, `results_period2/`.

```bash
python period2_extract.py    # -> out_period2/  (git-ignored, text-bearing)
python period2_results.py    # -> results_period2/  (prompt-free; needs the pm4py-ucm repo + radon)
python period2_figures.py    # -> results_period2/figures/figA..figE (both periods)
```

| Measure | Period 1 | Period 2 | Both |
|---|---|---|---|
| Sessions | 18 | 9 new + 1 continued | 27 |
| Substantive human turns | 317 | 123 | 440 |
| Agent tool actions | 10,328 | 4,553 | 14,881 |
| Active time | ≈65 h | ≈36 h | ≈101 h |
| Commits / releases | 151 / 20 | 161 / 16 | 312 / 36 |
| Test functions at period end | 691 | 1,174 | — |
| fix : feature | 2.3 : 1 | 1.6 : 1 | 2.1 : 1 |
| `corrects_agent` | 18.0% | 8.9% | 15.5% |
| `cross_cutting` | 9.8% | 12.2% | 10.5% |

`results_period2/summary.csv` has the full table; `quality_summary_v0.9.1.json`
has the static metrics and coverage (92% of the library) at v0.9.1.

**What differs from Period 1, and should be said whenever these numbers are used:**

- **Labels are not expert-verified.** `period2_labels.py` is a single
  context-aware LLM pass; the Period-1 gold labels were spot-checked by the
  author. `corrects_agent` was assigned conservatively, so its drop is the least
  certain figure.
- **Two sessions are excluded as off-topic** (paper editing, presentation
  preparation); see `EXCLUDED_SESSIONS` in `period2_labels.py`.
- **161 commits include 51 merge commits** (the project moved to pull requests;
  Period 1 had 3).
- **Six model versions** now appear (`opus-4-7`, `opus-4-8`, `fable-5` in Period 1;
  `opus-4-8`, `opus-5`, `fable-5-1`, `fable-5-2` in Period 2).
- **Period 1 can no longer be re-extracted from raw transcripts:** four of its 18
  transcripts are gone from the local store and one was truncated, so the frozen
  `out/` derivatives are the only source for it. `period2_extract.py` therefore
  reads only records stamped after the Period-1 cutoff.

### Event logs

| File | Content |
|---|---|
| `results/devlog.csv` / `.xes` | Period 1, unchanged: 285 cases · 8,739 events |
| `results_period2/devlog.csv` / `.xes` | Period 2, same schema: 125 cases · 3,314 events |
| `results_period2/devlog_all.csv` / `.xes` | Both periods: 410 cases · 12,053 events, plus a `case:period` attribute (1 or 2) |

Case ids continue across periods (1–374, then 375–534), so the combined log has
no collisions. As in Period 1, replays created by resumed or forked sessions are
dropped (1,226 of 4,553 raw tool calls in Period 2), and no path or command is
ever emitted. `case:period` and `agent_model` make before/after and
per-model comparisons a filter away.

## Notes / limitations

- `manual_labels.py` holds the gold-standard, context-aware labels (read with
  in-session neighbours). `classify_turns_llm.py` reproduces the labelling
  automatically; agreement against the gold set is the reported reliability.
- "Active time" sums inter-record gaps ≤10 min (a conservative floor).
- Token counts: *output* tokens are the effort proxy; cache-read tokens reflect
  context reuse, not generation.

## Analysis & figures

After the pipeline above, these produce the prompt-free tables and figures used
in the paper (all written to `results/`):

```bash
python agreement.py     # rule-vs-gold reliability -> results/method_agreement.csv
python em_topics.py      # effort per modeling concern + topic x intent cross-tab
python test_history.py   # full-history test growth -> results/tests_history.csv
python make_figures.py   # results/figures/fig1..fig5 .png
```

## Code-quality, security & architecture assessment

Independent third-party analyzers run over the PM4Py-UCM source (point
`PROJECT_REPO` at a checkout; defaults to a local path). They corroborate the
tool's own tests with external evidence.

```bash
export PROJECT_REPO=/path/to/pm4py-ucm        # or set the Windows env var
pip install radon bandit pylint import-linter pip-audit pytest-cov
python quality_static.py    # radon (complexity/MI/size) + bandit (SAST) -> results/quality_summary.json
python quality_history.py   # maintainability/complexity per release -> results/quality_history.csv
python make_quality_fig.py  # results/figures/fig_quality.png
lint-imports --config importlinter.ini                 # architecture contracts
pyreverse -o png -p UCMmeta pm4py_ucm/objects/ucm/obj.py  # metamodel class diagram
```

### Dependency, supply-chain & mutation checks

Three further analyzers complement the static/security scan above. They need
network or extra tooling, so they are optional; the commands and the environment
notes needed to reproduce them are:

```bash
# 1) Dependency CVEs (pip-audit, via the OSV database)
pip install pip-audit
pip-audit -r web/requirements.txt -s osv        # audits the resolved dependency closure
# On a host behind a TLS-inspecting proxy, route verification through the OS trust
# store first:  pip install truststore  &&  python -c "import truststore; truststore.inject_into_ssl()"

# 2) Supply-chain posture (OpenSSF Scorecard, local mode -- file/workflow checks)
docker run --rm -v "$PWD:/repo" gcr.io/openssf/scorecard:stable --local /repo
# Full checks (Branch-Protection, Code-Review, Maintained, CI-Tests) need the
# GitHub-hosted repo + a token; run the Scorecard GitHub Action for the citable score.

# 3) Mutation testing (mutmut) of a module against its focused tests
pip install "mutmut==2.4.4"                      # 2.4.x for native Windows; 3.x needs WSL
PYTHONIOENCODING=utf-8 mutmut run \
  --paths-to-mutate pm4py_ucm/algo/discovery/scenarios/expression_minimizer.py \
  --runner "python -m pytest -x -q tests/test_expression_minimizer.py"
```

A full-project Scorecard score and full-suite mutation run remain best suited to CI
(scripted for the camera-ready); the commands above reproduce the reported figures.

## Applying the method to another project

The scripts are parameterized so the same analysis runs on any Claude-Code-assisted
project — only the configuration and the labels differ.

**Inputs.** (1) The target project's *Claude Code transcripts*: Claude Code stores
these under `~/.claude/projects/`, one folder per working directory, named by that
directory's absolute path with `/`, `\`, `:` replaced by `-` (e.g.
`C--Users-you-Code-myproject`); git worktrees appear as sibling folders whose name
contains `worktrees-`. (2) The project's *git checkout* (for commit/test/quality
metrics). (3) The *import package name(s)* to analyse.

**Configuration (environment variables; defaults reproduce the PM4Py-UCM study).**

| Variable | Used by | Meaning |
|---|---|---|
| `CLAUDE_PROJECTS_DIR` | `extract_claude_sessions` | transcript store (default `~/.claude/projects`) |
| `PROJECT_KEYWORD` | `extract_claude_sessions` | substring of the project folder name(s); analyses `*<keyword>*` (default `pm4py-ucm`) |
| `EXCLUDE_SESSIONS` | `extract_claude_sessions` | comma-separated session ids to drop (default: the study's three) |
| `PROJECT_REPO` | `extract_git`, `test_history`, `quality_*` | path to the git checkout |
| `PROJECT_PACKAGE` / `PROJECT_PACKAGES` | `quality_history` / `quality_static` | import package(s) to analyse (default `pm4py_ucm` / `pm4py_ucm,web`) |

```bash
export CLAUDE_PROJECTS_DIR=~/.claude/projects PROJECT_KEYWORD=myproject
export PROJECT_REPO=/path/to/myproject PROJECT_PACKAGE=mypkg PROJECT_PACKAGES=mypkg
python extract_claude_sessions.py    # -> out/  (sessions, turns, tool calls)
python make_review.py                # -> out/turns_for_review.txt (inspect; choose EXCLUDE_SESSIONS)
python classify_turns_llm.py         # automated labels (needs ANTHROPIC_API_KEY)
python extract_git.py && python test_history.py && python make_figures.py
python quality_static.py && python quality_history.py && python make_quality_fig.py
```

**Reusable vs. project-specific.**
- *Reusable as-is:* `extract_claude_sessions.py`, `extract_git.py`, `test_history.py`,
  `make_review.py`, `agreement.py`, `make_figures.py`, and the quality scripts.
- *Replace:* `manual_labels.py` holds **this study's** 374 gold labels; create your own
  or use `classify_turns_llm.py` (auto-label, then hand-validate a sample). The
  interaction taxonomy itself is reusable.
- *Adapt:* the topic keywords in `em_topics.py` are domain-specific — edit them to your
  project's concerns.

## Data model

The pipeline turns the raw development record into a small set of prompt-free
records — the CSV/JSON schemas in `results/` and `out/`. Their structure:

![Data model of the reflexive-mining pipeline: Project, Session, UserTurn, ToolCall, TurnLabel, TopicAssignment, Commit, ReleaseTag, TestSnapshot, QualityMetrics](diagrams/data_model.png)

## Online appendix & diagrams

- `appendix/labelling_reliability.md` — the full keyword-baseline vs. gold-label
  comparison (per-class precision/recall and Cohen's kappa) referenced from the paper;
  its data is `appendix/method_agreement.csv` (also in `results/`).
- `diagrams/pm4py_ucm_metamodel.png` — the UCM/URN object model (auto-generated by
  `pyreverse` from `obj.py`); `diagrams/pm4py_ucm_architecture.png` — the package
  dependency graph.

## Citation & Zenodo deposit

This repository is the replication package for the PoEM 2026 paper submission
*"Building a Process-Modeling Tool using Agentic AI: An Experience Report on
PM4Py-UCM"* (D. Amyot).
A versioned snapshot is archived on Zenodo: **DOI
[10.5281/zenodo.21611544](https://doi.org/10.5281/zenodo.21611544)**. Deposit metadata
is in `.zenodo.json` and `CITATION.cff`; the paper's own DOI will be added once
assigned. Licensed under MIT (`LICENSE`); PM4Py-UCM itself is GPL-3.0-or-later.
