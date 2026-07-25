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
