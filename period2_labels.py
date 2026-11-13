# -*- coding: utf-8 -*-
"""Period-2 labels: gid -> "primary [flags...]" for every unique Period-2 turn.

Same taxonomy and codes as ``manual_labels.py``. Produced on 2026-11-13 by ONE
context-aware LLM pass (Claude) over the turns and their in-session neighbours.
Unlike the Period-1 gold labels, these were NOT spot-checked by the domain
expert: treat ``ca`` (corrects_agent) in particular as provisional. It was only
assigned when a turn clearly pointed at something the agent had just delivered
wrong.

Primary codes: feat fix refc test dsgn docs rel data clar meta other intr
Flags: cc(cross_cutting) ca(corrects_agent) ui(user_incorrect) rw(rework) sc(scope_change)
"""
# Sessions in the project folders that are not tool development (left out entirely).
EXCLUDED_SESSIONS = {"4538e353": "PoEM/JURIX paper editing", "312f4040": "presentation preparation"}
# Unique turns that are near-duplicates of another turn (a fork re-sent the request).
DROP = {426: "near-duplicate of 427 (forked session)"}

L = """375 fix|376 rel cc|377 feat cc|378 rel|379 dsgn|380 dsgn|381 fix ca cc|382 feat|383 rel|384 feat|385 feat sc|
386 fix|387 meta|388 meta|389 rel|390 fix ca rw|391 feat|392 dsgn|393 clar|394 fix|395 rel|396 fix|397 fix ca|
398 clar|399 fix rw|400 fix|401 rel|402 rel cc|403 fix ca|404 feat|405 feat|406 feat|407 meta|408 rel|409 test|
410 fix|411 rel cc|412 meta|413 feat cc|414 docs cc ca|415 clar|416 rel|417 rel|418 feat|419 rel|420 feat|
421 fix ca|422 feat|423 fix ca|424 fix|425 rel|427 test|428 other|429 fix ca|430 rel|431 test|432 fix|
433 dsgn cc|434 rel|435 other|436 docs cc|437 docs|438 docs ca|447 fix ca|448 rel|449 rel|450 fix|451 rel|
452 test|453 fix|454 rel|455 other|470 dsgn|471 dsgn|472 rel|473 feat|474 feat|475 feat|476 feat|477 fix ca|
478 other|479 fix|480 clar|481 meta|482 clar|483 rel cc|484 other|485 fix|486 fix|487 rel|488 test|489 test|
490 rel|491 clar|492 rel|493 rel|494 rel|495 other|496 rel|497 clar|498 dsgn|499 feat|500 feat|501 clar|
502 docs cc|503 meta|504 dsgn|505 rel|506 fix|507 rel|508 rel|509 rel|510 rel|511 other|512 rel|513 other|
514 docs|515 rel|516 meta|517 docs cc|518 other|519 other|520 other|521 other|522 clar|523 fix|524 fix cc|
525 other|526 other|527 rel|528 fix cc|529 fix|530 clar|531 rel|532 rel cc|533 clar|534 clar"""
