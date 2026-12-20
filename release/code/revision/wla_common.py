"""Shared immutable-read layer for the WWW 2027 review-address work.

Every review task reads the original crawl artifacts through this module and
nothing else, so that (a) no task can accidentally rewrite a raw record and
(b) every reported number carries an explicit denominator and dedup policy.

Raw inputs (read-only, never written by anything under wwwreviews/):
  data/domain_manifest.jsonl           3,000 original candidates (seed 1337)
  data/domain_manifest_extended.jsonl  7,500 extension candidates (seed 4242)
  output/widgets.jsonl                 original crawl rows
  output/widgets_extended.jsonl        extension crawl rows
  data/vendor_evidence.json            32-vendor disclosure registry
  output/robots_audit_sample.jsonl     requests-UA robots replay (preliminary)
  output/robots_audit_urllib_replay.jsonl  true-code-path robots replay
  output/recrawl_skipped_corrected.jsonl   bounded corrected re-fetch

`bootstrap_ci` reimplements common/llm_client.py's function bit-for-bit
(same RNG, same n_boot=2000, same seed=0) so the revised tables are directly
comparable to the submitted ones, without importing the openai-dependent
module.
"""
from __future__ import annotations

import json
import os
from collections import Counter

# ---------------------------------------------------------------- paths

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
#: In the development tree the revision workspace was REPO_ROOT/wwwreviews,
#: with results/, tex/, recovery/ and annotation/ inside it. This release
#: groups those by kind instead -- generated outputs under results/, the
#: human-study material under data/. Detect which layout we are in rather
#: than hard-coding either, so the task scripts run unmodified in both.
_DEV = os.path.join(REPO_ROOT, "wwwreviews")
if os.path.isdir(_DEV):
    REVIEW_ROOT = _DEV
    RESULTS = os.path.join(REVIEW_ROOT, "results")
    TEX = os.path.join(REVIEW_ROOT, "tex")
    RECOVERY = os.path.join(REVIEW_ROOT, "recovery")
    ANNOTATION = os.path.join(REVIEW_ROOT, "annotation")
else:
    REVIEW_ROOT = REPO_ROOT
    RESULTS = os.path.join(REPO_ROOT, "results", "reconciliation")
    TEX = os.path.join(REPO_ROOT, "results", "tables")
    RECOVERY = os.path.join(REPO_ROOT, "data", "recovery")
    ANNOTATION = os.path.join(REPO_ROOT, "data", "annotation")

MANIFEST_ORIG = os.path.join(REPO_ROOT, "data", "domain_manifest.jsonl")
MANIFEST_EXT = os.path.join(REPO_ROOT, "data", "domain_manifest_extended.jsonl")
WIDGETS_ORIG = os.path.join(REPO_ROOT, "output", "widgets.jsonl")
WIDGETS_EXT = os.path.join(REPO_ROOT, "output", "widgets_extended.jsonl")
VENDOR_EVIDENCE = os.path.join(REPO_ROOT, "data", "vendor_evidence.json")
ROBOTS_REQUESTS = os.path.join(REPO_ROOT, "output", "robots_audit_sample.jsonl")
ROBOTS_URLLIB = os.path.join(REPO_ROOT, "output", "robots_audit_urllib_replay.jsonl")
RECRAWL = os.path.join(REPO_ROOT, "output", "recrawl_skipped_corrected.jsonl")

RUN_ID = "wwwreviews-2026-12-17"
SNAPSHOT_ORIG = "2026-10-14/2026-10-15"   # original 3,000-domain crawl
SNAPSHOT_EXT = "2026-10-18/2026-10-19"    # 7,500-domain extension crawl
SNAPSHOT_ROBOTS = "2026-10-24"            # robots replay + corrected re-fetch


def _jsonl(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def read_jsonl(path):
    return list(_jsonl(path))


# ------------------------------------------------------------- loaders

def manifest(which="combined"):
    """Candidate manifest rows. 'orig' = 3,000, 'ext' = 7,500, 'combined' = 10,500."""
    if which == "orig":
        return read_jsonl(MANIFEST_ORIG)
    if which == "ext":
        return read_jsonl(MANIFEST_EXT)
    return read_jsonl(MANIFEST_ORIG) + read_jsonl(MANIFEST_EXT)


def crawl_rows(which="combined"):
    """Raw crawl rows, duplicates NOT removed. Adds `cohort` and `row_index`."""
    out = []
    if which in ("orig", "combined"):
        for i, r in enumerate(_jsonl(WIDGETS_ORIG)):
            out.append({**r, "cohort": "original", "row_index": i})
    if which in ("ext", "combined"):
        base = len(out)
        for i, r in enumerate(_jsonl(WIDGETS_EXT)):
            out.append({**r, "cohort": "extension", "row_index": base + i})
    return out


def dedup(rows, policy="first_ok_wins"):
    """Collapse duplicated domain_ids under an explicit, named policy.

    first_ok_wins  -- the policy the submitted paper's numbers were produced
                      under (03b_analyze_combined.py): an 'ok' row beats any
                      non-ok row; among several 'ok' rows the earliest wins.
    last_ok_wins   -- same, but the latest 'ok' row wins.
    first_row_wins -- keep the first row seen regardless of status.
    last_row_wins  -- keep the last row seen regardless of status.
    """
    by = {}
    for r in rows:
        d = r["domain_id"]
        cur = r.get("fetch_status")
        prev = by.get(d)
        if policy == "first_row_wins":
            by.setdefault(d, r)
        elif policy == "last_row_wins":
            by[d] = r
        elif policy == "first_ok_wins":
            if cur != "ok":
                by.setdefault(d, r)
            elif prev is None or prev.get("fetch_status") != "ok":
                by[d] = r
        elif policy == "last_ok_wins":
            if cur != "ok":
                by.setdefault(d, r)
            else:
                by[d] = r
        else:
            raise ValueError(f"unknown dedup policy {policy!r}")
    return list(by.values())


def vendor_registry():
    """(registry_dict, methodology_string). 32 vendors."""
    with open(VENDOR_EVIDENCE, encoding="utf-8") as f:
        reg = json.load(f)
    meth = reg.pop("_methodology", None)
    return reg, meth


def fetch_class(row):
    """Three-way fetch outcome used throughout the paper."""
    s = row.get("fetch_status")
    if s == "ok":
        return "ok"
    if s == "skipped_robots_disallow":
        return "skipped_robots_disallow"
    return "errored"


# ----------------------------------------------------- detector views

#: The 20 vendors whose hostname fingerprints were in the detector that
#: actually ran (02_detect_widgets.py / 02c_detect_widgets_extended.py).
ORIGINAL_VENDORS = [
    "Intercom", "Drift", "Zendesk", "Salesforce (Agentforce/LiveAgent)",
    "HubSpot", "Freshworks/Freshchat", "Tidio", "Crisp", "LiveChat",
    "Tawk.to", "Olark", "Ada", "Kustomer", "Gorgias", "LivePerson",
    "Genesys", "Sierra", "Decagon", "Forethought", "Chatbot.com",
]


def detection_branch(row):
    """Which detector branch produced this row's positive label.

    'vendor'      -- a VENDOR_HOST_FINGERPRINTS hostname matched (row-level 'D')
    'generic_only'-- only a GENERIC_SELECTORS DOM hit (row-level 'E')
    'negative'    -- neither fired (row-level 'F')
    None          -- page was never fetched, so the detector never ran
    """
    if row.get("fetch_status") != "ok":
        return None
    if row.get("provider_candidate"):
        return "vendor"
    if row.get("widget_present"):
        return "generic_only"
    return "negative"


def bootstrap_ci(values, n_boot=2000, alpha=0.05, seed=0):
    """Percentile bootstrap CI -- identical to common/llm_client.bootstrap_ci."""
    import numpy as np
    arr = np.array(values, dtype=float)
    if len(arr) == 0:
        return {"mean": None, "lo": None, "hi": None, "n": 0}
    rng = np.random.default_rng(seed)
    n = len(arr)
    boot_means = rng.choice(arr, size=(n_boot, n), replace=True).mean(axis=1)
    lo, hi = np.percentile(boot_means, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"mean": float(arr.mean()), "lo": float(lo), "hi": float(hi), "n": int(n)}


def rate_ci(k, n, **kw):
    """Bootstrap CI for k successes out of n, matching the paper's construction."""
    return bootstrap_ci([1] * k + [0] * (n - k), **kw)


def wilson(k, n, z=1.959963984540054):
    """Wilson score interval -- reported alongside the bootstrap for small k."""
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5)
    return ((c - r) / d, (c + r) / d)


def fmt_pct(x, nd=1):
    return "--" if x is None else f"{100 * x:.{nd}f}"


def counter_table(rows, key):
    return Counter(key(r) for r in rows)


def write_json(name, obj):
    os.makedirs(RESULTS, exist_ok=True)
    path = os.path.join(RESULTS, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, sort_keys=False, default=str)
    return path


def write_csv(name, header, rows):
    import csv
    os.makedirs(RESULTS, exist_ok=True)
    path = os.path.join(RESULTS, name)
    with open(path, "w", newline="", encoding="utf-8") as f:
        wtr = csv.writer(f)
        wtr.writerow(header)
        wtr.writerows(rows)
    return path


def write_tex(name, body):
    os.makedirs(TEX, exist_ok=True)
    path = os.path.join(TEX, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(body if body.endswith("\n") else body + "\n")
    return path
