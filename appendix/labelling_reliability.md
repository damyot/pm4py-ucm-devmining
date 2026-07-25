# Online Appendix — Reliability of the keyword baseline classifier

*(Supplementary material for the PoEM 2026 paper; archived on Zenodo.)*

To establish whether the interaction taxonomy could be applied cheaply, we
compared a transparent, keyword-based classifier (`classify_turns.py`) against
the context-aware **gold** labels (`manual_labels.py`) on the 317 substantive
turns. Alignment is by `(session, timestamp)`; the gold labels are treated as
ground truth. All inputs and scripts are released so the numbers can be
regenerated (`agreement.py` → `results/method_agreement.csv`).

## Primary intent

Overall agreement **accuracy = 32.2%**, **Cohen's κ = 0.25** (fair). The
classifier under-detects fixes (many are phrased without lexical cues) and
over-assigns generic buckets.

| Primary intent | gold n | precision | recall | F1 |
|---|--:|--:|--:|--:|
| fix | 107 | 0.83 | 0.22 | 0.35 |
| clarification | 51 | 0.58 | 0.43 | 0.49 |
| feature | 47 | 0.28 | 0.32 | 0.30 |
| release_ops | 34 | 0.41 | 0.53 | 0.46 |
| docs | 26 | 0.53 | 0.31 | 0.39 |
| design | 24 | 0.31 | 0.21 | 0.25 |
| meta_process | 21 | 0.60 | 0.43 | 0.50 |
| data_analysis | 4 | 0.05 | 0.25 | 0.09 |
| refactor | 2 | 0.00 | 0.00 | 0.00 |
| test_qa | 1 | 0.00 | 0.00 | 0.00 |

## Cross-cutting flags

| Flag | gold n | precision | recall | F1 |
|---|--:|--:|--:|--:|
| cross_cutting | 31 | 0.57 | 0.90 | 0.70 |
| rework | 8 | 0.15 | 0.75 | 0.24 |
| scope_change | 4 | 0.03 | 0.25 | 0.06 |
| corrects_agent | 57 | 0.00 | 0.00 | 0.00 |
| user_incorrect | 1 | 0.00 | 0.00 | 0.00 |

## Conclusion

The keyword baseline is adequate only for **lexically-marked** categories —
notably `cross_cutting` (F1 = 0.70), which is signalled by concrete nouns
(README, notebook, save/load, tests). It is **precise but low-recall** on fixes
(P = 0.83, R = 0.22) and **entirely fails** on the semantically-defined flags
`corrects_agent` and `user_incorrect` (F1 = 0.00): recognising that a turn
*corrects the agent* or *retracts a request* requires reading the surrounding
exchange, not matching keywords. This is the empirical justification for the
context-aware (LLM-assisted / expert) labelling used in the main paper.
