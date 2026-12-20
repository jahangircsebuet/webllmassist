"""M05 -- tests for the corrected termination/resume logic.

Reproduces the exact failure that left 195 domains unattempted, shows the fixed
ledger does not reproduce it, and covers duplicate rows, crashes, restarts,
retry budgets and truncated writes before any recovery collection is attempted.
"""
from __future__ import annotations

import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "code"))
from m05_corrected_crawler import RunLedger, SingleInstanceLock  # noqa: E402

MANIFEST = [{"domain_id": f"d{i:04d}", "canonical_domain": f"s{i}.example"} for i in range(10)]


def ok(m):
    return {**m, "fetch_status": "ok", "widget_present": False}


def test_the_original_defect_reproduced(tmp_path):
    """Line-counting progress stops early exactly when duplicates exist."""
    out = tmp_path / "w.jsonl"
    with open(out, "w") as f:
        for m in MANIFEST[:6]:
            f.write(json.dumps(ok(m)) + "\n")
        for m in MANIFEST[:4]:                       # 4 duplicates
            f.write(json.dumps(ok(m)) + "\n")
    lines = sum(1 for _ in open(out))
    led = RunLedger(str(out), target=10)
    assert lines == 10, "the OLD predicate sees 10 and declares the run complete"
    assert led.n_unique_done() == 6, "only 6 unique domains actually have an outcome"
    assert not led.is_complete(), "the fixed predicate keeps going"
    assert len(led.pending(MANIFEST)) == 4, "the 4 that would have been silently dropped"


def test_duplicate_warning_surfaces_the_cause(tmp_path):
    out = tmp_path / "w.jsonl"
    with open(out, "w") as f:
        for m in MANIFEST[:3] + MANIFEST[:3]:
            f.write(json.dumps(ok(m)) + "\n")
    warn = RunLedger(str(out), target=10).duplicate_warning()
    assert warn and "3 duplicate output rows" in warn


def test_record_is_idempotent_per_domain(tmp_path):
    out = tmp_path / "w.jsonl"
    led = RunLedger(str(out), target=10)
    assert led.record(ok(MANIFEST[0])) is True
    assert led.record(ok(MANIFEST[0])) is False, "a terminal domain is never rewritten"
    assert led.n_lines() == 1 and led.n_unique_done() == 1


def test_resume_after_a_crash_continues_not_restarts(tmp_path):
    out = tmp_path / "w.jsonl"
    led = RunLedger(str(out), target=10)
    for m in MANIFEST[:4]:
        led.record(ok(m))
    del led
    led2 = RunLedger(str(out), target=10)      # simulate process restart
    assert led2.n_unique_done() == 4
    assert [m["domain_id"] for m in led2.pending(MANIFEST)] == \
           [m["domain_id"] for m in MANIFEST[4:]]


def test_truncated_final_line_is_skipped_and_retried(tmp_path):
    out = tmp_path / "w.jsonl"
    with open(out, "w") as f:
        f.write(json.dumps(ok(MANIFEST[0])) + "\n")
        f.write('{"domain_id": "d0001", "fetch_sta')      # SIGKILL mid-write
    led = RunLedger(str(out), target=10)
    assert led.n_unique_done() == 1
    assert MANIFEST[1] in led.pending(MANIFEST), "the half-written domain is re-run"


def test_transient_error_is_retried_then_terminal(tmp_path):
    out = tmp_path / "w.jsonl"
    led = RunLedger(str(out), target=10, max_retries=2)
    m = MANIFEST[0]
    for _ in range(3):
        if led.should_attempt(m["domain_id"]):
            led.record({**m, "fetch_status": "error: TimeoutError"})
    assert led.attempts[m["domain_id"]] == 3
    assert not led.should_attempt(m["domain_id"]), "retry budget is enforced"


def test_no_domain_ends_with_no_recorded_outcome(tmp_path):
    """The property the 195 violated: every manifest domain must end with a status."""
    out = tmp_path / "w.jsonl"
    led = RunLedger(str(out), target=len(MANIFEST), max_retries=0)
    for m in MANIFEST[:7]:
        led.record(ok(m))
    for m in MANIFEST[7:]:
        led.attempts[m["domain_id"]] = 1          # tried, never produced a row
    n = led.finalise_exhausted(MANIFEST)
    assert n == 3
    led2 = RunLedger(str(out), target=len(MANIFEST))
    assert set(led2.outcomes) == {m["domain_id"] for m in MANIFEST}
    assert all(r["fetch_status"] != "no_outcome" for r in led2.outcomes.values())
    exhausted = [r for r in led2.outcomes.values() if r["fetch_status"] == "exhausted_retries"]
    assert len(exhausted) == 3
    assert all("NOT a negative" in r["note"] for r in exhausted)


def test_single_instance_lock_blocks_a_second_writer(tmp_path):
    out = str(tmp_path / "w.jsonl")
    with SingleInstanceLock(out):
        with pytest.raises(RuntimeError, match="another crawler is writing"):
            with SingleInstanceLock(out):
                pass
    with SingleInstanceLock(out):   # released cleanly, so a later run can start
        pass


def test_target_reached_only_on_unique_outcomes(tmp_path):
    out = tmp_path / "w.jsonl"
    led = RunLedger(str(out), target=len(MANIFEST))
    for m in MANIFEST:
        led.record(ok(m))
    assert led.is_complete() and led.n_unique_done() == len(MANIFEST)
    assert led.pending(MANIFEST) == []
