"""Regression tests over the reconciliation outputs.

These pin the arithmetic a reviewer can check by hand. If the raw records or a
dedup policy ever change, these fail rather than letting a revised number drift
silently away from the submitted one.

Run: python3 -m pytest wwwreviews/tests/test_reconciliation.py -v
     (cwd = 04_webllmassist; requires wwwreviews/run_all.py to have run)
"""
from __future__ import annotations

import csv
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "code"))
import wla_common as W  # noqa: E402


def load(name):
    path = os.path.join(W.RESULTS, name)
    if not os.path.exists(path):
        pytest.skip(f"{name} not generated yet -- run wwwreviews/run_all.py")
    if name.endswith(".json"):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ------------------------------------------------------- raw-record identities

def test_cohort_flow_identity():
    """10,500 = 4,806 fetched + 3,412 robots-skipped + 2,087 errored + 195 never attempted."""
    rows = W.dedup(W.crawl_rows("combined"), "first_ok_wins")
    man = W.manifest("combined")
    attempted = {r["domain_id"] for r in rows}
    counts = {k: sum(1 for r in rows if W.fetch_class(r) == k)
              for k in ("ok", "skipped_robots_disallow", "errored")}
    never = sum(1 for m in man if m["domain_id"] not in attempted)
    assert len(man) == 10_500
    assert counts == {"ok": 4806, "skipped_robots_disallow": 3412, "errored": 2087}
    assert never == 195
    assert sum(counts.values()) + never == len(man)


def test_detection_branch_identity():
    """839 positives = 278 vendor + 561 generic-only; 3,967 predicted negatives."""
    fetched = [r for r in W.dedup(W.crawl_rows("combined"), "first_ok_wins")
               if r["fetch_status"] == "ok"]
    branches = {b: sum(1 for r in fetched if W.detection_branch(r) == b)
                for b in ("vendor", "generic_only", "negative")}
    assert branches == {"vendor": 278, "generic_only": 561, "negative": 3967}
    assert branches["vendor"] + branches["generic_only"] == 839
    assert sum(branches.values()) == 4806


def test_never_attempted_all_decile_10():
    rows = W.dedup(W.crawl_rows("combined"), "first_ok_wins")
    attempted = {r["domain_id"] for r in rows}
    never = [m for m in W.manifest("combined") if m["domain_id"] not in attempted]
    assert {m["popularity_decile"] for m in never} == {10}


def test_bootstrap_matches_submitted_ci():
    """Our reimplemented bootstrap must reproduce the submitted 17.5 [16.5, 18.5]."""
    fetched = [r for r in W.dedup(W.crawl_rows("combined"), "first_ok_wins")
               if r["fetch_status"] == "ok"]
    ci = W.bootstrap_ci([1 if r.get("widget_present") else 0 for r in fetched])
    assert round(100 * ci["mean"], 1) == 17.5
    assert round(100 * ci["lo"], 1) == 16.5
    assert round(100 * ci["hi"], 1) == 18.5


@pytest.mark.parametrize("policy,expected", [
    ("first_ok_wins", 839), ("last_ok_wins", 837),
])
def test_dedup_policy_is_load_bearing_but_small(policy, expected):
    """first-ok-wins is the submitted policy; the alternative moves 2 detections."""
    rows = W.dedup(W.crawl_rows("combined"), policy)
    assert sum(1 for r in rows
               if r["fetch_status"] == "ok" and r.get("widget_present")) == expected


# ------------------------------------------------------------ E01 reconciliation

def test_e01_has_no_mismatches():
    rows = load("e01_baseline_reconciliation.csv")
    bad = [r for r in rows if r["status"] == "MISMATCH"]
    assert not bad, f"{len(bad)} submitted values no longer reproduce: " \
                    f"{[(r['check_id'], r['quantity']) for r in bad[:5]]}"
    assert len(rows) > 200


# ------------------------------------------------------------- E02 robots audit

def test_e02_stage_transition_is_one_domain():
    """263/10 vs 262/11 is one domain re-observed 2.5h later, not a contradiction."""
    rec = load("e02_reconciliation.json")
    t = rec["transition_263_10_to_262_11"]
    assert t["resolved"] is True
    assert len(t["domains_changed"]) == 1
    assert rec["stage_3_recheck_before_refetch"]["judged_fetchable"] == 273
    assert rec["stage_3_recheck_before_refetch"]["refetched_ok"] == 266
    assert rec["stage_3_recheck_before_refetch"]["widget_positives"] == 38


def test_e02_no_401_was_ever_observed():
    rec = load("e02_reconciliation.json")
    s2 = rec["stage_2_true_code_path_replay"]
    assert s2["n_401"] == 0 and s2["n_403"] == 263


@pytest.mark.parametrize("status,decision", [
    (401, "SKIP"), (403, "SKIP"), (404, "FETCH"), (429, "FETCH"),
    (500, "SKIP"), (503, "SKIP"), (200, "FETCH"),
])
def test_e02_parser_semantics(status, decision):
    """The decision table must stay pinned to the stdlib parser's real behaviour."""
    rows = load("e02_robots_semantics.csv")
    got = [r for r in rows if r["status"] == str(status)]
    assert got, f"no semantics row for status {status}"
    for r in got:
        if status == 200 and "blocking" in r["robots.txt response"]:
            continue  # the one 200 case that legitimately skips
        assert r["crawler decision"].startswith(decision), (status, r["crawler decision"])


# ------------------------------------------------------------------ E03 schema

def test_e03_deployment_is_unknown_everywhere():
    """No row may ever inherit a deployment claim from its vendor."""
    path = os.path.join(W.RESULTS, "e03_rows_v2.jsonl")
    if not os.path.exists(path):
        pytest.skip("run wwwreviews/run_all.py")
    n = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            n += 1
            assert r["deployment_evidence"] == "unknown"
            assert (r["vendor_disclosure"] == "not_applicable") == (r["vendor_attributed"] is None)
    assert n == 10_500


def test_e03_migration_is_lossless():
    ct = load("e03_crosstab.csv")
    by = {r["detection_evidence"]: r for r in ct}
    assert int(by["vendor_fingerprint"]["all"]) == 278
    assert int(by["generic_dom_only"]["all"]) == 561
    assert int(by["none"]["all"]) == 3967
    assert int(by["not_observed"]["all"]) == 3412 + 2087 + 195


# -------------------------------------------------------------- E04 rules

def test_e04_generic_firings_are_declared_unrecoverable():
    reg = load("e04_rule_registry.json")
    cov = reg["replay_coverage"]
    assert cov["generic_only_positives"] == 561
    assert cov["generic_only_rule_recoverable"] == 0
    assert cov["vendor_positives_replayable"] + cov["vendor_positives_not_replayable"] == 278


def test_e04_filter_removes_clinic_domains():
    """The IB-001 'nic.' term silently removes *clinic.* from the frame."""
    audit = load("e04_filter_audit.json")
    ex = audit["systematic_pattern_found"]["examples"]
    assert "clevelandclinic.org" in ex and "mayoclinic.com" in ex
    assert audit["eligible_after_both"] == 93_761


# ------------------------------------------------------------- E09 registry

def test_e09_denominators_cannot_be_conflated():
    r = load("e09_registry_reconciliation.json")
    d = r["dictionaries"]
    assert d["original_20"]["vendors"] == 20 and d["original_20"]["detected"] == 13
    assert d["extended_12"]["vendors"] == 12 and d["extended_12"]["detected"] == 8
    assert d["combined_32"]["detected"] == 21, "13 of 32 is the submitted conflation"
    assert d["original_20"]["sites"] == 278
    assert r["rates"]["with_extended_rescan"]["k"] == 854


# ------------------------------------------------------------ E10 sensitivity

def test_e10_headline_is_robust():
    """Every analysis-choice variation must stay within 1 pp of the headline."""
    rows = load("e10_sensitivity.csv")
    base = next(float(r["pct"]) for r in rows if r["kind"] == "baseline")
    robust = [float(r["pct"]) for r in rows if r["kind"] == "robustness"]
    assert base == pytest.approx(17.46, abs=0.01)
    assert max(abs(p - base) for p in robust) < 1.0, robust


def test_e10_anomalous_host_exclusion_matches_plan():
    rows = load("e10_sensitivity.csv")
    r = next(r for r in rows if r["configuration"].startswith("Excl. 27 anomalous"))
    assert (int(r["numerator"]), int(r["denominator"])) == (812, 4806)
    assert float(r["pct"]) == pytest.approx(16.90, abs=0.01)


def test_e10_bounds_are_reported_and_wide():
    rows = load("e10_sensitivity.csv")
    bounds = [float(r["pct"]) for r in rows if r["kind"] == "non-identified bound"]
    assert len(bounds) == 2
    assert min(bounds) == pytest.approx(7.99, abs=0.01)
    assert max(bounds) == pytest.approx(62.22, abs=0.01)


def test_e10_projection_reproduces_the_paper_interval():
    """E4's 16.2% [14.6, 17.9] must come from the joint resample, not a binomial CI."""
    rows = load("e10_sensitivity.csv")
    r = next(r for r in rows if r["kind"] == "projection")
    assert float(r["pct"]) == pytest.approx(16.2, abs=0.05)
    assert float(r["ci_lo"]) == pytest.approx(14.6, abs=0.15)
    assert float(r["ci_hi"]) == pytest.approx(17.9, abs=0.15)
